"""What a place decided, by topic (#5595): ``GET /api/places/{jurisdiction_id}/decision-topics``.

Counts ``public.item_interestingness`` (one row per decision read from a recorded meeting) for one government, by its exact
id, and groups the counts under the short list of topics in ``api/decision_topics.py``. ``GET /api/decisions`` with the same
``jurisdiction_id`` and ``topic`` (and ``sort=recent``, which leaves nothing out) lists the decisions behind each count, from the
same table and the same list, so a count and the list it opens are always equal.
"""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, HTTPException
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.decision_topics import DECISION_TOPICS, topic_of
from api.place_scope import clean_place_id
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)

_COUNTS_SQL = """
    SELECT primary_theme, count(*)::int AS decisions
    FROM item_interestingness
    WHERE jurisdiction_id = $1
    GROUP BY primary_theme
"""
_MEETINGS_SQL = "SELECT count(DISTINCT meeting_id)::int FROM item_interestingness WHERE jurisdiction_id = $1"


class DecisionTopicCount(BaseModel):
    """One topic of the short list and how many of the place's decisions belong to it."""

    slug: str = Field(description="The value the ``topic`` filter of GET /api/decisions takes.")
    label: str
    decisions: int


class PlaceDecisionTopicsResponse(BaseModel):
    jurisdiction_id: str
    total: int = Field(description="Every decision we have read for the place, those that fit no topic included.")
    meetings: int = Field(description="The recorded meetings those decisions come from.")
    topics: list[DecisionTopicCount] = Field(description="Largest first; a topic with no decision is left out.")


@router.get("/{jurisdiction_id}/decision-topics", response_model=PlaceDecisionTopicsResponse)
async def place_decision_topics(jurisdiction_id: str) -> PlaceDecisionTopicsResponse:
    """How many of one government's decisions belong to each topic. Zeros and an empty list when we have read none.

    Example::

        GET /api/places/tuscaloosa_0177256/decision-topics
    """
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    if place_id is None:
        raise HTTPException(status_code=422, detail="Invalid jurisdiction_id")
    with tracer.start_as_current_span("place-decision-topics") as span:
        span.set_attribute("place.jurisdiction_id", place_id)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(_COUNTS_SQL, place_id)
                meetings = int(await conn.fetchval(_MEETINGS_SQL, place_id) or 0) if rows else 0
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Place decision topics query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to load the topics") from None
        counts: Counter[str] = Counter()
        for r in rows:
            if topic := topic_of(r["primary_theme"]):
                counts[topic.slug] += r["decisions"]
        # sorted() keeps the short list's own order between two topics of one size.
        topics = sorted(
            (DecisionTopicCount(slug=t.slug, label=t.label, decisions=counts[t.slug]) for t in DECISION_TOPICS if counts[t.slug]),
            key=lambda t: -t.decisions,
        )
        total = sum(r["decisions"] for r in rows)
        span.set_attribute("place.decisions", total)
        return PlaceDecisionTopicsResponse(jurisdiction_id=place_id, total=total, meetings=meetings, topics=topics)
