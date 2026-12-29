"""What was decided and said about places in one census tract (#5463). Information and research only.

A reader's saved neighborhood is a block group; its first 11 digits are the tract.
"""

from __future__ import annotations

from typing import Any

import asyncpg
from core_lib.privacy import is_school_board
from fastapi import APIRouter, HTTPException, Path
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import safe_sql
from api.privacy_redaction import ensure_officials, redact_headline, redact_text
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)

LIMIT = 100

_SAFE = safe_sql("t.place_name", "t.item_label", "t.quote", "t.meeting_title", "d.headline")
_FROM = (
    "FROM meeting_place_tract t LEFT JOIN LATERAL (SELECT headline, decision_statement, outcome FROM event_decision "
    "WHERE event_decision_id = t.event_decision_id ORDER BY extracted_at DESC LIMIT 1) d ON true "
    f"WHERE t.tract_geoid = $1 AND {_SAFE}"
)
CLIPS_SQL = (
    "SELECT t.meeting_key, t.place_name, t.place_type, t.is_private_home, t.quote, t.start_seconds, t.state_code, "
    "t.jurisdiction_name, t.meeting_date, t.meeting_title, t.video_url "
    f"{_FROM} AND NOT t.is_private_home ORDER BY t.meeting_date DESC NULLS LAST, t.meeting_key, t.start_seconds LIMIT {LIMIT}"
)
DECISIONS_SQL = (
    "SELECT * FROM (SELECT DISTINCT ON (t.meeting_key, coalesce(t.event_decision_id, t.item_label)) "
    "t.meeting_key, t.event_decision_id, coalesce(d.headline, t.item_label) AS headline, d.decision_statement, d.outcome, t.state_code, "
    f"t.jurisdiction_name, t.meeting_date, t.meeting_title, t.video_url {_FROM} "
    "AND coalesce(d.headline, t.item_label) IS NOT NULL "
    "ORDER BY t.meeting_key, coalesce(t.event_decision_id, t.item_label)) x "
    f"ORDER BY meeting_date DESC NULLS LAST, meeting_key LIMIT {LIMIT}"
)


class TractDecision(BaseModel):
    meeting_key: str
    event_decision_id: str | None = None
    headline: str
    outcome: str | None = None
    state_code: str
    jurisdiction_name: str | None = None
    meeting_date: str | None = None
    meeting_title: str | None = None


class TractClip(BaseModel):
    meeting_key: str
    place: str
    place_type: str
    quote: str | None = None
    start_seconds: int | None = None
    url: str | None = None
    state_code: str
    jurisdiction_name: str | None = None
    meeting_date: str | None = None
    meeting_title: str | None = None


class TractRecords(BaseModel):
    tract_geoid: str
    decisions: list[TractDecision] = []
    clips: list[TractClip] = []


def clip_url(video_url: str | None, start: int | None) -> str | None:
    """The recording at the quote, for YouTube; the recording or meeting page otherwise."""
    if not video_url or not video_url.startswith(("http://", "https://")):
        return None
    if start is None or ("youtube.com/watch" not in video_url and "youtu.be/" not in video_url):
        return video_url
    return f"{video_url}{'&' if '?' in video_url else '?'}t={start}s"


def _clean(text: str | None, row: Any) -> str | None:
    if not text:
        return None
    place = row["jurisdiction_name"] or ""
    return redact_text(text, row["state_code"], place, is_school_board(place, None))


def _headline(row: Any) -> str | None:
    place = row["jurisdiction_name"] or ""
    return redact_headline(row["headline"], row["decision_statement"], row["state_code"], place, is_school_board(place, None))


@router.get("/tract/{tract_geoid}", response_model=TractRecords)
async def tract_records(tract_geoid: str = Path(pattern=r"^\d{11}$")) -> TractRecords:
    """Decisions and clips about places in one census tract, newest first."""
    with tracer.start_as_current_span("places-tract"):
        try:
            pool = await get_db_pool()
            await ensure_officials()
            async with pool.acquire() as conn:
                decisions = await conn.fetch(DECISIONS_SQL, tract_geoid)
                clips = await conn.fetch(CLIPS_SQL, tract_geoid)
        except (asyncpg.PostgresError, OSError, RuntimeError) as e:
            logger.warning("places tract: could not be read ({})", type(e).__name__)
            raise HTTPException(status_code=503, detail="This lookup is unavailable right now.") from None
    day = lambda r: r["meeting_date"].isoformat() if r["meeting_date"] else None  # noqa: E731
    return TractRecords(
        tract_geoid=tract_geoid,
        decisions=[
            TractDecision(
                meeting_key=r["meeting_key"], event_decision_id=r["event_decision_id"],
                headline=_headline(r) or "Local decision", outcome=r["outcome"], state_code=r["state_code"],
                jurisdiction_name=r["jurisdiction_name"], meeting_date=day(r), meeting_title=_clean(r["meeting_title"], r),
            )
            for r in decisions
        ],
        clips=[
            TractClip(
                meeting_key=r["meeting_key"],
                place=_clean(r["place_name"], r) or r["place_type"],
                place_type=r["place_type"], quote=_clean(r["quote"], r), start_seconds=r["start_seconds"],
                url=clip_url(r["video_url"], r["start_seconds"]), state_code=r["state_code"],
                jurisdiction_name=r["jurisdiction_name"], meeting_date=day(r), meeting_title=_clean(r["meeting_title"], r),
            )
            for r in clips
        ],
    )  # fmt: skip
