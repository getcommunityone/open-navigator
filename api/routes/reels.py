"""Ready-to-play clips for the Reels page (#5432).

``GET /api/reels?topic=&limit=&offset=``

Reads ``public.decision_clip`` (one row per decision with a playable YouTube moment) and, when a topic is asked,
``public.decision_clip_topic``. Both are dbt models: nothing is derived here. Listings that hold unsafe words are left
out of the items and the total (``api.content_safety``), and headlines pass through name redaction (#1468).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.content_safety import is_unsafe, safe_sql
from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topics import _DETAIL_SQL

router = APIRouter(prefix="/reels", tags=["reels"])
tracer = trace.get_tracer(__name__)

_COLUMNS = """c.event_decision_id, c.event_meeting_id, c.video_id, c.window_start_seconds, c.clip_end_seconds,
    c.headline, c.jurisdiction_name, c.state_code, c.state, c.body_name, c.meeting_date"""
_SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name")
_TOPIC_FROM = "decision_clip c JOIN decision_clip_topic t ON t.event_decision_id = c.event_decision_id"

# Without a topic: every meeting's first clip, newest meeting first, then every meeting's second clip, and so on.
_ITEMS_SQL = f"""
    SELECT {_COLUMNS}
    FROM decision_clip c
    WHERE {_SAFE}
    ORDER BY c.meeting_clip_number, c.meeting_date DESC NULLS LAST, c.event_decision_id
    LIMIT $1 OFFSET $2
"""
_COUNT_SQL = f"SELECT count(*) FROM decision_clip c WHERE {_SAFE}"

_TOPIC_ITEMS_SQL = f"""
    SELECT {_COLUMNS}
    FROM {_TOPIC_FROM}
    WHERE t.topic_id = $1::int AND {_SAFE}
    ORDER BY c.meeting_date DESC NULLS LAST, c.meeting_clip_number, c.event_decision_id
    LIMIT $2 OFFSET $3
"""
_TOPIC_COUNT_SQL = f"SELECT count(*) FROM {_TOPIC_FROM} WHERE t.topic_id = $1::int AND {_SAFE}"


class ReelClip(BaseModel):
    event_decision_id: str
    event_meeting_id: int
    video_id: str
    start_seconds: float
    #: Where the page stops playing: at most 60 seconds after ``start_seconds``.
    end_seconds: float
    headline: str
    jurisdiction_name: str | None = None
    state_code: str | None = None
    state: str | None = None
    body_name: str | None = None
    # Bare ISO date string (YYYY-MM-DD) or None.
    meeting_date: str | None = None


class ReelList(BaseModel):
    items: list[ReelClip]
    #: Clips matching the same filters as ``items``.
    total: int
    #: The slug the ``topic`` filter resolved to; null when no topic was asked.
    topic: str | None = None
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
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        body_name=r["body_name"],
        meeting_date=r["meeting_date"].isoformat() if r["meeting_date"] else None,
    )


@router.get("", response_model=ReelList)
async def list_reels(
    topic: str | None = Query(None, description="Optional topic slug (query_id) or numeric id."),
    limit: int = Query(12, ge=1, le=60, description="Page size (1..60)."),
    offset: int = Query(0, ge=0, description="Pagination offset."),
) -> ReelList:
    """Clips of meeting decisions that can be played now. Without a topic, one clip from each of the newest meetings
    comes first; with a topic, the newest meetings' clips. A topic with no clips is an empty list; an unknown topic
    is 404."""
    ref = (topic or "").strip()
    with tracer.start_as_current_span("reels-list") as span:
        span.set_attribute("reels.topic", ref)
        span.set_attribute("reels.limit", limit)
        span.set_attribute("reels.offset", offset)
        slug: str | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if ref:
                    # The lookup GET /api/topics/{ref}/status uses: slug or id, a curated topic first (#4361).
                    found = await conn.fetchrow(_DETAIL_SQL, ref)
                    if found is None:
                        raise HTTPException(status_code=404, detail="Unknown topic.")
                    slug = found["query_id"]
                    with tracer.start_as_current_span("reels-list.query"):
                        total = await conn.fetchval(_TOPIC_COUNT_SQL, found["topic_id"])
                        rows = await conn.fetch(_TOPIC_ITEMS_SQL, found["topic_id"], limit, offset)
                else:
                    with tracer.start_as_current_span("reels-list.query"):
                        total = await conn.fetchval(_COUNT_SQL)
                        rows = await conn.fetch(_ITEMS_SQL, limit, offset)
        except HTTPException:
            raise
        except Exception as exc:
            logger.exception("reels list failed")
            span.record_exception(exc)
            # A failed query is not "no clips" (#816).
            raise HTTPException(status_code=503, detail="Clips are unavailable right now.") from exc

        # A second check in Python (AGENTS.md, "Content safety"). SQL is the count's source; say so if the two differ.
        safe = [r for r in rows if not is_unsafe(r["headline"], r["body_name"], r["jurisdiction_name"])]
        dropped = len(rows) - len(safe)
        if dropped:
            logger.warning("reels: Python filter dropped {} row(s) after SQL safe_sql() (topic={})", dropped, slug)
        total = max(int(total or 0) - dropped, 0)
        span.set_attribute("reels.total", total)
        return await redact_response(
            ReelList(items=[_clip(r) for r in safe], total=total, topic=slug, limit=limit, offset=offset),
            SNIPPET_FIELDS,
        )
