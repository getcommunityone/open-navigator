"""
Topic unit readings (#3025): a state's map numbers for one topic, from the unit readings.

``GET /api/topics/{topic_slug}/unit-readings?state=``
    Per government, from ``topic_place_reading``: the meetings where the topic came up and the public comments about
    it, as two separate counts, plus the comments reported in Open Publica's AI summary on a line of their own. The
    same counts, rules and response as ``GET /api/data-centers/unit-readings`` (#3006), for any topic the unit
    readings cover. A topic or state with no unit readings, or a database without the table, answers 200 with
    ``available: false`` and nothing invented.

What "for" and "against" mean for each topic, and the rules that keep a guess out of the counts, are in
``web_docs/docs/development/topic-unit-readings.md``.
"""

from __future__ import annotations

import re

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import Field

from api.routes.data_center_unit_readings import (
    COUNT_FIELDS,
    DataCenterUnitReadingsResponse,
    shape_unit_readings,
)
from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/topics", tags=["topics"])
tracer = trace.get_tracer(__name__)

_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")

TOPIC_PLACE_READING_SQL = (
    "SELECT r.topic_id, r.place_key, r.state, r.jurisdiction_id, r.jurisdiction_name, r.jurisdiction_type, "
    "r.county_geoid, j.geoid::text AS geoid, j.latitude, j.longitude, "
    + ", ".join(f"r.{f}" for f in COUNT_FIELDS)
    + ", r.first_meeting_date, r.last_meeting_date, r.last_read_at "
    "FROM topic_place_reading r "
    "LEFT JOIN jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id "
    "WHERE r.topic_slug = $1 AND r.state_code = $2 "
    "ORDER BY r.discussion_meetings DESC, r.place_key"
)
"""One topic's (``$1``) rows of ``topic_place_reading`` for a state (``$2``), with what a map needs to draw them."""


class TopicUnitReadingsResponse(DataCenterUnitReadingsResponse):
    topic_slug: str = Field(..., description="The topic asked for (curated_topics.query_id).")
    topic_id: int | None = Field(None, description="The topic's id; null when the topic has no unit readings here.")


@router.get("/{topic_slug}/unit-readings", response_model=TopicUnitReadingsResponse)
async def topic_unit_readings(
    topic_slug: str,
    state: str = Query(..., description="2-letter state code."),
) -> TopicUnitReadingsResponse:
    """
    A state's map numbers for one topic from the unit readings: meetings where the topic came up, and public comments
    about it (for, against, asked a question, no side, unclear), per government.

    The two are separate counts. Comments reported in Open Publica's AI summary have their own line and are never
    added to the public comments. A meeting that matches no county is in ``unplaced`` and in no place. A speaker is
    counted as public only with evidence (an introduction, a chair's call or an opened comment section), and a reading
    below 0.8 is unclear, never neutral. What "for" and "against" mean depends on the topic.

    Example:
        GET /api/topics/short-term-rentals/unit-readings?state=AL
    """
    slug = (topic_slug or "").strip().lower()
    if not _SLUG.match(slug):
        raise HTTPException(status_code=400, detail="topic_slug must be a topic slug such as short-term-rentals.")
    code = _state_code(state)
    if not code:
        raise HTTPException(status_code=400, detail="state must be a 2-letter state code.")
    with tracer.start_as_current_span("topics.unit-readings") as span:
        span.set_attribute("unit_readings.topic_slug", slug)
        span.set_attribute("unit_readings.state_code", code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(TOPIC_PLACE_READING_SQL, slug, code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("unit_readings.relation_missing", True)
            logger.warning("topics: 'topic_place_reading' isn't here yet ({}); unavailable", e)
            return TopicUnitReadingsResponse(topic_slug=slug, state_code=code)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("topic unit readings error (topic={}, state={}): {}", slug, code, e)
            raise HTTPException(status_code=500, detail="Failed to load topic unit readings")
        shaped = shape_unit_readings(code, rows)
        topic_id = next((int(r["topic_id"]) for r in rows or [] if r["topic_id"] is not None), None)
        span.set_attribute("unit_readings.available", shaped.available)
        span.set_attribute("unit_readings.places", len(shaped.by_place))
        return TopicUnitReadingsResponse(topic_slug=slug, topic_id=topic_id, **shaped.model_dump())
