"""Ready-to-play clips for the Reels page (#5432, #5580).

``GET /api/reels?topic=&place=&theme=&block=&block_group=&tract=&fallback=&limit=&offset=``

Reads ``public.decision_clip`` (one row per decision with a playable YouTube moment), ``public.decision_clip_topic``
when a topic is asked, and ``public.meeting_place_tract`` when a Census block (15 digits), block group (12 digits), or
tract (11 digits) is asked. All are dbt models: nothing is derived here. Private-home rows are always excluded from
playable clips (``NOT mpt.is_private_home``), and GEOIDs are never logged or attached to trace spans. Listings that
hold unsafe words are left out of the items and the total (``api.content_safety``), and headlines pass through name
redaction (#1468).
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import is_unsafe, safe_sql
from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topics import _DETAIL_SQL

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

GeoScope = Literal["block", "block_group", "tract", "place"]
_CensusScope = Literal["block", "block_group", "tract"]
_GEO_COLUMNS: dict[_CensusScope, str] = {
    "block": "block_geoid",
    "block_group": "block_group_geoid",
    "tract": "tract_geoid",
}

_COLUMNS = """c.event_decision_id, c.event_meeting_id, c.video_id, c.window_start_seconds, c.clip_end_seconds,
    c.headline, c.jurisdiction_id, c.jurisdiction_name, c.state_code, c.state, c.body_name, c.meeting_date,
    c.outcome, c.vote_yes, c.vote_no,
    (SELECT e.decision_statement FROM event_decision e WHERE e.event_decision_id = c.event_decision_id
     ORDER BY e.extracted_at DESC LIMIT 1) AS decision_statement"""
_SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
# Every meeting's first clip, newest meeting first, then every meeting's second clip, and so on.
_ALL_ORDER = "c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.event_decision_id"
# Within one topic, place, theme, or Census area: the newest meetings' clips.
_FILTERED_ORDER = "c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.event_decision_id"
#: The decision's own theme, from its latest reading. The Topic map counts themes with the same join, so the counts match.
THEME_JOIN = """ JOIN LATERAL (
        SELECT e.primary_theme FROM event_decision e
        WHERE e.event_decision_id = c.event_decision_id ORDER BY e.extracted_at DESC LIMIT 1
    ) d ON true"""


def _queries(
    topic_id: int | None,
    place: str | None,
    theme: str | None = None,
    geo_scope: _CensusScope | None = None,
    geo_id: str | None = None,
) -> tuple[str, str, list[int | str]]:
    """(count SQL, items SQL, filter parameters). The items SQL takes LIMIT and OFFSET after the filter parameters.

    Only fixed text goes into the SQL; the reader's values are bound parameters.
    """
    source, where, params = "decision_clip c", [_SAFE], []
    if topic_id is not None:
        params.append(topic_id)
        source += " JOIN decision_clip_topic t ON t.event_decision_id = c.event_decision_id"
        where.append(f"t.topic_id = ${len(params)}::int")
    if place is not None:
        params.append(place)
        where.append(f"c.jurisdiction_id = ${len(params)}::text")
    if theme is not None:
        params.append(theme)
        source += THEME_JOIN
        where.append(f"d.primary_theme = ${len(params)}::text")
    if geo_scope is not None and geo_id is not None:
        col = _GEO_COLUMNS[geo_scope]
        params.append(geo_id)
        where.append(
            "EXISTS (SELECT 1 FROM meeting_place_tract mpt "
            f"WHERE mpt.event_decision_id = c.event_decision_id AND NOT mpt.is_private_home AND mpt.{col} = ${len(params)}::text)"
        )
    body = f"FROM {source} WHERE {' AND '.join(where)}"
    order = _FILTERED_ORDER if params else _ALL_ORDER
    page = f"LIMIT ${len(params) + 1} OFFSET ${len(params) + 2}"
    return f"SELECT count(*) {body}", f"SELECT {_COLUMNS} {body} ORDER BY {order} {page}", params


def _geo_steps(
    block: str | None,
    block_group: str | None,
    tract: str | None,
    place: str | None,
    fallback: bool,
) -> list[tuple[GeoScope | None, _CensusScope | None, str | None, str | None]]:
    """Ordered ``(label, census_scope, geoid, place_filter)`` steps to try for a request."""
    if block is not None:
        if not fallback:
            return [("block", "block", block, place)]
        steps: list[tuple[GeoScope | None, _CensusScope | None, str | None, str | None]] = [
            ("block", "block", block, None),
            ("block_group", "block_group", block[:12], None),
            ("tract", "tract", block[:11], None),
        ]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    if block_group is not None:
        if not fallback:
            return [("block_group", "block_group", block_group, place)]
        steps = [
            ("block_group", "block_group", block_group, None),
            ("tract", "tract", block_group[:11], None),
        ]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    if tract is not None:
        if not fallback:
            return [("tract", "tract", tract, place)]
        steps = [("tract", "tract", tract, None)]
        if place is not None:
            steps.append(("place", None, None, place))
        return steps
    return [(None, None, None, place)]


class ReelClip(WithDecisionSentence):
    event_decision_id: str
    event_meeting_id: int
    video_id: str
    start_seconds: float
    #: Where the page stops playing: at most 60 seconds after ``start_seconds``.
    end_seconds: float
    headline: str
    jurisdiction_id: str | None = None
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    body_name: str | None = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    meeting_date: str | None = None
    #: The record's own word for what was decided ("Approved", "Tabled"); null when the record has none.
    outcome: str | None = None
    #: Null when the record has no count; never 0 in its place.
    vote_yes: int | None = None
    vote_no: int | None = None


class ReelList(BaseModel):
    items: list[ReelClip]
    #: Clips matching the same filters as ``items``.
    total: int
    #: The slug the ``topic`` filter resolved to; null when no topic was asked.
    topic: str | None = None
    #: The ``place`` filter as asked; null when no place was asked.
    place: str | None = None
    #: The geographic level that matched when a Census filter was asked (``block``, ``block_group``, ``tract``, or ``place``).
    matched_scope: GeoScope | None = None
    limit: int
    offset: int


def _clip(r) -> ReelClip:
    return ReelClip(
        event_decision_id=r["event_decision_id"],
        event_meeting_id=r["event_meeting_id"],
        video_id=r["video_id"],
        start_seconds=float(r["window_start_seconds"]),
        end_seconds=float(r["clip_end_seconds"]),
        headline=r["headline"],
        decision_statement=r["decision_statement"],
        jurisdiction_id=r["jurisdiction_id"],
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        body_name=r["body_name"],
        meeting_date=r["meeting_date"].isoformat() if r["meeting_date"] else None,
        outcome=r["outcome"],
        vote_yes=r["vote_yes"],
        vote_no=r["vote_no"],
    )


@router.get("", response_model=ReelList)
async def list_reels(
    topic: str | None = Query(None, description="Optional topic slug (query_id) or numeric id."),
    place: str | None = Query(
        None, min_length=1, max_length=120, description="Optional jurisdiction_id of one place, e.g. mobile_0150000."
    ),
    theme: str | None = Query(
        None, min_length=1, max_length=120, description="Optional theme, as GET /api/reels/overview lists it, e.g. Zoning and Land Use."
    ),
    block: str | None = Query(
        None, pattern=r"^\d{15}$", description="Optional 15-digit 2020 Census block GEOID."
    ),
    block_group: str | None = Query(
        None, pattern=r"^\d{12}$", description="Optional 12-digit Census block group GEOID."
    ),
    tract: str | None = Query(
        None, pattern=r"^\d{11}$", description="Optional 11-digit Census tract GEOID."
    ),
    fallback: bool = Query(
        False,
        description="When true with block, block_group, or tract, widen through parent Census areas (and place, if given) if a narrower level has no clips.",
    ),
    limit: int = Query(12, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> ReelList:
    """Clips of meeting decisions that can be played now. Without a topic, one clip from each of the newest meetings
    comes first; with a topic, place, theme, or Census area (or several), the newest meetings' clips. A place, theme,
    Census area, or known topic with no clips is an empty list; an unknown topic is 404."""
    geo_count = sum(x is not None for x in (block, block_group, tract))
    if geo_count > 1:
        raise HTTPException(status_code=422, detail="Pass at most one of block, block_group, or tract.")
    requested_scope: _CensusScope | None = (
        "block" if block is not None else "block_group" if block_group is not None else "tract" if tract is not None else None
    )
    steps = _geo_steps(block, block_group, tract, place, fallback)
    ref = (topic or "").strip()
    with tracer.start_as_current_span("reels-list") as span:
        span.set_attribute("reels.topic", ref)
        span.set_attribute("reels.place", place or "")
        span.set_attribute("reels.theme", theme or "")
        # Never attach Census GEOIDs to spans or logs (reader privacy).
        span.set_attribute("reels.geo_scope", requested_scope or "")
        span.set_attribute("reels.fallback", fallback)
        span.set_attribute("reels.limit", limit)
        span.set_attribute("reels.offset", offset)
        slug: str | None = None
        topic_id: int | None = None
        total = 0
        rows: list = []
        matched_scope: GeoScope | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if ref:
                    # The lookup GET /api/topics/{ref}/status uses: slug or id, a curated topic first (#4361).
                    found = await conn.fetchrow(_DETAIL_SQL, ref)
                    if found is None:
                        raise HTTPException(status_code=404, detail="Unknown topic.")
                    slug, topic_id = found["query_id"], found["topic_id"]
                with tracer.start_as_current_span("reels-list.query"):
                    if len(steps) == 1:
                        label, census_scope, geoid, step_place = steps[0]
                        count_sql, items_sql, params = _queries(topic_id, step_place, theme, census_scope, geoid)
                        total = int(await conn.fetchval(count_sql, *params) or 0)
                        rows = await conn.fetch(items_sql, *params, limit, offset)
                        if label is not None and total > 0:
                            matched_scope = label
                    else:
                        for label, census_scope, geoid, step_place in steps:
                            count_sql, items_sql, params = _queries(topic_id, step_place, theme, census_scope, geoid)
                            step_total = int(await conn.fetchval(count_sql, *params) or 0)
                            if step_total > 0:
                                total = step_total
                                rows = await conn.fetch(items_sql, *params, limit, offset)
                                matched_scope = label
                                break
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("reels list failed")
            span.record_exception(exc)
            # A failed query is not "no clips" (#816).
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from exc

        # A second check in Python (AGENTS.md, "Content safety"). SQL is the count's source; say so if the two differ.
        safe = [r for r in rows if not is_unsafe(r["headline"], r["body_name"], r["jurisdiction_name"], r["outcome"])]
        dropped = len(rows) - len(safe)
        if dropped:
            logger.warning("reels: Python filter dropped {} row(s) after SQL safe_sql() (topic={})", dropped, slug)
        total = max(int(total or 0) - dropped, 0)
        if total == 0:
            matched_scope = None
        span.set_attribute("reels.total", total)
        span.set_attribute("reels.matched_scope", matched_scope or "")
        return await redact_response(
            ReelList(
                items=[_clip(r) for r in safe],
                total=total,
                topic=slug,
                place=place,
                matched_scope=matched_scope,
                limit=limit,
                offset=offset,
            ),
            SNIPPET_FIELDS | {"outcome"},
        )
