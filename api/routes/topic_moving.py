"""
Where a topic is moving (#2182): the places active on it in the last weeks, from our own meetings.

``GET /api/topics/{topic}/moving?state=&days=&limit=``
    Places with a meeting on the topic in the window (``public.topic_transcript_link``, the keyword links with their
    highlighted passage), grouped by government. Each place gets one status from the meeting readings
    (``public.proposition_meeting_reading``), strongest first:

    - ``acted``: a body adopted, adopted with changes, or rejected an item on it;
    - ``active_debate``: the public spoke on both sides (both heard at one meeting, or for at one and against at
      another);
    - ``moving``: it was on an agenda and continued, referred or studied, or discussed with no action;
    - ``came_up``: it came up, and no reading shows more (yet).

    ``status_basis`` says in words what the status rests on, with the date. Places are ordered by status, then by
    latest meeting. Each place carries its latest meeting's title, highlighted passage (match evidence) and link.

``{topic}`` is the topic's slug or numeric id. Dates go on the wire as ISO strings. Built only from our meetings: never
from another product's list.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Any, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.privacy_redaction import SNIPPET_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _iso, _state_code, _state_name, _topic_key

router = APIRouter(prefix="/api/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

Status = Literal["acted", "active_debate", "moving", "came_up"]
STATUS_ORDER: tuple[Status, ...] = ("acted", "active_debate", "moving", "came_up")
MAX_PLACES = 60

ACTED = {"adopted": "adopted", "adopted_with_changes": "adopted with changes", "rejected": "rejected"}
MOVING = {"continued": "continued", "referred_or_studied": "referred or studied", "discussed_no_action": "discussed with no action"}


class MovingPlace(BaseModel):
    jurisdiction_name: str
    state_code: str | None = None
    state: str | None = None
    status: Status
    status_basis: str
    meetings: int
    latest_date: str | None = None
    title: str | None = None
    evidence_passage: str | None = None
    source_url: str | None = None


class MovingCounts(BaseModel):
    acted: int = 0
    active_debate: int = 0
    moving: int = 0
    came_up: int = 0


class TopicMoving(BaseModel):
    topic_id: int | None = None
    topic_slug: str
    state_code: str | None = None
    state: str | None = None
    days: int
    available: bool = False
    total_places: int = 0
    counts: MovingCounts = MovingCounts()
    places: list[MovingPlace] = []


_TOPIC_SQL = "SELECT topic_id, query_id FROM civicsearch_topic WHERE query_id = $1::text OR topic_id::text = $1::text LIMIT 1"

# $1 topic_id, $2 state (or null), $3 days. One row per meeting with its readings folded to flags.
_MEETINGS_SQL = """
    WITH m AS (
        SELECT DISTINCT ON (x.video_id)
               x.video_id, x.state_code, x.state, x.jurisdiction_name, x.event_date, x.event_title, x.video_url,
               x.evidence_passage
        FROM topic_transcript_link x
        WHERE x.topic_id = $1::int
          AND x.event_date >= current_date - $3::int
          AND x.jurisdiction_name IS NOT NULL
          AND ($2::text IS NULL OR x.state_code = $2::text)
        ORDER BY x.video_id, x.n_keyword_hits DESC NULLS LAST
    ),
    r AS (
        SELECT p.video_id,
               (array_agg(p.label ORDER BY p.label) FILTER (
                   WHERE p.axis = 'outcome' AND p.label IN ('adopted', 'adopted_with_changes', 'rejected')))[1] AS acted_label,
               (array_agg(p.label ORDER BY p.label) FILTER (
                   WHERE p.axis = 'outcome' AND p.label IN ('continued', 'referred_or_studied', 'discussed_no_action')))[1] AS moving_label,
               bool_or(p.axis = 'public_presence' AND p.label = 'both_heard') AS both_heard,
               bool_or(p.axis = 'public_presence' AND p.label = 'for_only') AS public_for,
               bool_or(p.axis = 'public_presence' AND p.label = 'against_only') AS public_against
        FROM proposition_meeting_reading p
        WHERE p.topic_id = $1::int AND p.video_id IN (SELECT video_id FROM m)
        GROUP BY p.video_id
    )
    SELECT m.*, r.acted_label, r.moving_label, r.both_heard, r.public_for, r.public_against
    FROM m
    LEFT JOIN r USING (video_id)
"""


def _day(d: date | None) -> str:
    return f"{d:%b} {d.day}, {d.year}" if d else "a recent meeting"


def place_status(meetings: list[dict[str, Any]]) -> tuple[Status, str]:
    """The strongest status any of the place's meetings supports, and what it rests on (newest meeting first)."""
    ms = sorted(meetings, key=lambda r: r.get("event_date") or date.min, reverse=True)
    for r in ms:
        if r.get("acted_label") in ACTED:
            return "acted", f"A body {ACTED[r['acted_label']]} an item on it on {_day(r.get('event_date'))}."
    both = next((r for r in ms if r.get("both_heard")), None)
    if both:
        return "active_debate", f"The public spoke on both sides on {_day(both.get('event_date'))}."
    f = next((r for r in ms if r.get("public_for")), None)
    a = next((r for r in ms if r.get("public_against")), None)
    if f and a:
        return "active_debate", f"The public spoke for it on {_day(f.get('event_date'))} and against it on {_day(a.get('event_date'))}."
    for r in ms:
        if r.get("moving_label") in MOVING:
            return "moving", f"On the agenda on {_day(r.get('event_date'))}: {MOVING[r['moving_label']]}."
    n = len(ms)
    return "came_up", f"Came up in {n} {'meeting' if n == 1 else 'meetings'}; no reading shows an action or a debate yet."


def shape_places(rows: list[dict[str, Any]]) -> list[MovingPlace]:
    groups: dict[tuple[str | None, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("jurisdiction_name"):
            groups[(r.get("state_code"), r["jurisdiction_name"])].append(r)
    out: list[MovingPlace] = []
    for (code, name), ms in groups.items():
        status, basis = place_status(ms)
        latest = max(ms, key=lambda r: r.get("event_date") or date.min)
        out.append(
            MovingPlace(
                jurisdiction_name=name,
                state_code=code,
                state=_state_name(latest.get("state"), code),
                status=status,
                status_basis=basis,
                meetings=len(ms),
                latest_date=_iso(latest.get("event_date")),
                title=latest.get("event_title"),
                evidence_passage=latest.get("evidence_passage"),
                source_url=latest.get("video_url"),
            )
        )
    out.sort(key=lambda p: (STATUS_ORDER.index(p.status), -(date.fromisoformat(p.latest_date).toordinal() if p.latest_date else 0), -p.meetings, p.jurisdiction_name))
    return out


@router.get("/{topic}/moving", response_model=TopicMoving)
async def topic_moving(
    topic: str = Path(..., description="Topic slug or numeric id."),
    state: str | None = Query(None, description="Optional 2-letter state code."),
    days: int = Query(45, ge=7, le=180, description="Window in days back from today (7..180)."),
    limit: int = Query(12, ge=1, le=MAX_PLACES, description="Places returned (1..60); counts cover the scope."),
) -> TopicMoving:
    key = _topic_key(topic)
    state_code = _state_code(state)
    with tracer.start_as_current_span("topic-moving") as span:
        span.set_attribute("topics.topic", key)
        span.set_attribute("topics.state", state_code or "")
        empty = TopicMoving(topic_slug=key, state_code=state_code, state=_state_name(None, state_code), days=days)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                t = await conn.fetchrow(_TOPIC_SQL, key)
                if t is None:
                    raise HTTPException(status_code=404, detail="Unknown topic.")
                rows = [dict(r) for r in await conn.fetch(_MEETINGS_SQL, t["topic_id"], state_code, days)]
        except HTTPException:
            raise
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            logger.warning("topic moving: relation not published yet ({})", e)
            return empty
        except Exception as exc:
            logger.exception("topic moving failed")
            span.record_exception(exc)
            raise HTTPException(status_code=503, detail="Where this topic is moving is unavailable right now.") from exc

        places = shape_places(rows)
        counts = MovingCounts(**{s: sum(1 for p in places if p.status == s) for s in STATUS_ORDER})
        span.set_attribute("topics.moving_places", len(places))
        out = TopicMoving(
            topic_id=t["topic_id"],
            topic_slug=t["query_id"] or key,
            state_code=state_code,
            state=empty.state,
            days=days,
            available=True,
            total_places=len(places),
            counts=counts,
            places=places[:limit],
        )
        return await redact_response(out, SNIPPET_FIELDS, state_code=state_code)
