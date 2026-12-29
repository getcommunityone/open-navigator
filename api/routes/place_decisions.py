"""Every decided item on a place page (#3354): ``GET /api/places/{jurisdiction_id}/decisions``.

Reads ``public.meeting_decision_item`` joined with ``public.meeting_reading_vote`` (for
``video_url``) and ``public.civicsearch_topic`` (for ``topic_title`` / ``topic_query_id``).
Deterministic, read-only, information and research only.
"""

from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id
from api.privacy_redaction import (
    OfficialsSnapshot,
    current_officials_snapshot,
    ensure_officials,
    redact_text,
)
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["meetings"])
tracer = trace.get_tracer(__name__)

FilterMode = Literal["all", "close"]

_CLOSE_RESULTS = ("failed", "tabled", "continued", "withdrawn")


class PlaceDecisionItem(BaseModel):
    meeting_decision_item_id: str
    video_id: str
    item_id: str
    title: str
    result: str | None = None
    ayes: int | None = None
    nays: int | None = None
    is_split: bool = False
    amount_usd: float | None = Field(
        None,
        description="Largest dollar amount spoken in the item title or served turns; null when none.",
    )
    location_text: list[str] = Field(default_factory=list)
    location_lat: float | None = None
    location_lon: float | None = None
    businesses: list[str] = Field(default_factory=list)
    topic_id: int | None = None
    topic_query_id: str | None = None
    topic_title: str | None = None
    start_seconds: int | None = None
    meeting_date: str | None = None
    jurisdiction_id: str
    state_code: str | None = None
    state: str | None = None
    video_url: str | None = None


class PlaceDecisionsResponse(BaseModel):
    jurisdiction_id: str
    filter: FilterMode
    items: list[PlaceDecisionItem] = Field(default_factory=list)
    total: int = Field(0, description="Total matching decided items before limit.")
    close_count: int = Field(
        0,
        description="Count of failed, tabled, continued, withdrawn, or split (nays > 0) items for this place.",
    )


# $1 jurisdiction_id, $2 filter ('all'|'close'), $3 limit
DECISIONS_SQL = """
    WITH scoped AS (
        SELECT
            d.meeting_decision_item_id,
            d.video_id,
            d.item_id,
            d.title,
            d.result,
            d.ayes,
            d.nays,
            d.is_split,
            d.amount_usd,
            d.location_text,
            d.location_lat,
            d.location_lon,
            d.businesses,
            d.topic_id,
            t.query_id AS topic_query_id,
            t.name AS topic_title,
            d.start_seconds,
            d.meeting_date,
            d.jurisdiction_id,
            j.name AS jurisdiction_name,
            d.state_code,
            d.state,
            v.video_url,
            (
                d.is_split
                OR lower(coalesce(d.result, '')) = ANY($4::text[])
            ) AS is_close
        FROM meeting_decision_item AS d
        LEFT JOIN jurisdictions AS j
          ON j.jurisdiction_id = d.jurisdiction_id
        LEFT JOIN meeting_reading_vote AS v
          ON v.video_id = d.video_id AND v.item_id = d.item_id
        LEFT JOIN civicsearch_topic AS t
          ON t.topic_id = d.topic_id
        WHERE d.jurisdiction_id = $1::text
    ),
    counts AS (
        SELECT count(*) FILTER (WHERE is_close)::int AS close_count
        FROM scoped
    ),
    filtered AS (
        SELECT *
        FROM scoped
        WHERE $2::text = 'all' OR is_close
    )
    SELECT
        f.*,
        count(*) OVER ()::int AS total,
        c.close_count
    FROM filtered AS f
    CROSS JOIN counts AS c
    ORDER BY
        f.meeting_date DESC NULLS LAST,
        f.is_close DESC,
        f.start_seconds ASC NULLS LAST,
        f.video_id,
        f.item_id
    LIMIT $3
"""


def _row_to_item(r: dict[str, Any]) -> PlaceDecisionItem:
    d = r.get("meeting_date")
    amt = r.get("amount_usd")
    amount_val: float | None = None
    if isinstance(amt, (Decimal, int, float)):
        amount_val = float(amt)
    return PlaceDecisionItem(
        meeting_decision_item_id=str(r["meeting_decision_item_id"]),
        video_id=str(r["video_id"]),
        item_id=str(r["item_id"]),
        title=str(r["title"]),
        result=r.get("result"),
        ayes=r.get("ayes"),
        nays=r.get("nays"),
        is_split=bool(r.get("is_split", False)),
        amount_usd=amount_val,
        location_text=list(r.get("location_text") or []),
        location_lat=float(r["location_lat"]) if r.get("location_lat") is not None else None,
        location_lon=float(r["location_lon"]) if r.get("location_lon") is not None else None,
        businesses=list(r.get("businesses") or []),
        topic_id=r.get("topic_id"),
        topic_query_id=r.get("topic_query_id"),
        topic_title=r.get("topic_title"),
        start_seconds=r.get("start_seconds"),
        meeting_date=d.isoformat() if isinstance(d, date) else (str(d) if d else None),
        jurisdiction_id=str(r["jurisdiction_id"]),
        state_code=r.get("state_code"),
        state=r.get("state"),
        video_url=r.get("video_url"),
    )


def _redact_decision_items(
    items: list[PlaceDecisionItem],
    jurisdictions: list[str | None],
    snapshot: OfficialsSnapshot,
) -> list[PlaceDecisionItem]:
    """Redact private applicant names and home addresses in decided items (#5419); keep officials and businesses."""
    for item, juris_name in zip(items, jurisdictions, strict=True):
        orig_title = item.title
        redacted_title = redact_text(orig_title, item.state_code, juris_name, _officials=snapshot) or orig_title
        item.title = redacted_title
        item.businesses = [
            redact_text(b, item.state_code, juris_name, _officials=snapshot) or b
            for b in item.businesses
        ]
        dropped_home_address = False
        kept_locs: list[str] = []
        for loc in item.location_text:
            redacted_loc = redact_text(loc, item.state_code, juris_name, _officials=snapshot) or loc
            if "(address removed)" in redacted_loc:
                combined = (
                    redact_text(f"{orig_title} — {loc}", item.state_code, juris_name, _officials=snapshot) or ""
                )
                if redacted_title == orig_title and "(address removed)" not in combined:
                    kept_locs.append(loc)
                else:
                    dropped_home_address = True
            else:
                kept_locs.append(redacted_loc)
        item.location_text = kept_locs
        if dropped_home_address:
            item.location_lat = None
            item.location_lon = None
    return items


@router.get("/places/{jurisdiction_id}/decisions", response_model=PlaceDecisionsResponse)
async def get_place_decisions(
    jurisdiction_id: str = Path(..., min_length=1, max_length=128),
    filter: Annotated[
        FilterMode,
        Query(description="Show all decided items or only failed/tabled/continued/withdrawn/split votes."),
    ] = "all",
    limit: int = Query(50, ge=1, le=200),
) -> PlaceDecisionsResponse:
    """List every decided agenda item recorded for a place, newest first (#3354)."""
    pid = clean_place_id(jurisdiction_id)
    if not pid:
        raise HTTPException(status_code=400, detail="Invalid jurisdiction_id")

    with tracer.start_as_current_span("place_decisions.list") as span:
        span.set_attribute("place.jurisdiction_id", pid)
        span.set_attribute("place.filter", filter)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(DECISIONS_SQL, pid, filter, limit, list(_CLOSE_RESULTS))
        except asyncpg.UndefinedTableError:
            logger.warning("meeting_decision_item not published yet; returning empty list for {}", pid)
            return PlaceDecisionsResponse(jurisdiction_id=pid, filter=filter)
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("place decisions query failed for {}: {}", pid, exc)
            raise HTTPException(status_code=500, detail="Failed to load decided items.") from exc

    if not rows:
        return PlaceDecisionsResponse(jurisdiction_id=pid, filter=filter)

    row_dicts = [dict(r) for r in rows]
    first = row_dicts[0]
    items = [_row_to_item(r) for r in row_dicts]
    jurisdictions = [r.get("jurisdiction_name") for r in row_dicts]
    await ensure_officials()
    items = await asyncio.to_thread(_redact_decision_items, items, jurisdictions, current_officials_snapshot())
    return PlaceDecisionsResponse(
        jurisdiction_id=pid,
        filter=filter,
        items=items,
        total=int(first["total"]),
        close_count=int(first["close_count"]),
    )
