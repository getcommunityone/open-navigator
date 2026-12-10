"""
Topic unit readings (#3025, #3036): a state's map numbers for one topic and one period, from the unit readings.

``GET /api/topics/{topic_slug}/unit-readings?state=&window=``
    Per government, from ``topic_meeting_reading``: the meetings where the topic came up and the public comments about
    it, as two separate counts, plus the comments reported in Open Publica's AI summary on a line of their own. The
    same counts and rules as ``GET /api/data-centers/unit-readings`` (#3006), for any topic the unit readings cover,
    data centers included.

    ``window`` is the period counted, by the day of the meeting: ``quarter`` (the default: the past 92 days), ``year``
    (the past 366 days) or ``all`` (every meeting, including one whose date is not known). The response says which
    window it counted and its first day. ``window=all`` gives the numbers of ``topic_place_reading``.

    A topic or state with no unit readings at any time, or a database without the table, answers 200 with
    ``available: false`` and nothing invented. A state that has unit readings but no meeting in the window answers
    ``available: true`` with zero counts and no places.

What "for" and "against" mean for each topic, and the rules that keep a guess out of the counts, are in
``web_docs/docs/development/topic-unit-readings.md``.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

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

#: Period -> days back from today, by the day of the meeting. The same days as ``/api/lenses``. ``all``: no date filter.
WINDOW_DAYS: dict[str, int | None] = {"quarter": 92, "year": 366, "all": None}
DEFAULT_WINDOW = "quarter"

#: ``$3`` is the first day of the period, or null for all time (which also keeps a meeting with no known date).
_IN_WINDOW = "($3::date IS NULL OR r.meeting_date >= $3::date)"
_CONFIRMED = f"r.discussion = 'confirmed' AND {_IN_WINDOW}"

#: A meeting row (``topic_meeting_reading``) added up to each count a place carries, for the meetings in the period.
#: dbt test ``assert_topic_meeting_reading_adds_up_to_places`` holds the same sums to ``topic_place_reading``.
_MEETING_COUNTS: dict[str, str] = {
    "discussion_meetings": f"count(*) FILTER (WHERE {_CONFIRMED})",
    "discussion_meetings_youtube": f"count(*) FILTER (WHERE {_CONFIRMED} AND r.source = 'youtube')",
    "discussion_meetings_openpublica": f"count(*) FILTER (WHERE {_CONFIRMED} AND r.source = 'openpublica')",
    "meetings_unclear": f"count(*) FILTER (WHERE r.discussion = 'unclear' AND {_IN_WINDOW})",
    "meetings_with_public_comment": f"count(*) FILTER (WHERE r.public_comments > 0 AND {_IN_WINDOW})",
}
_SUMMED = tuple(f for f in COUNT_FIELDS if f not in _MEETING_COUNTS)

TOPIC_MEETING_READING_SQL = (
    "SELECT max(r.topic_id) AS topic_id, r.place_key, max(r.state) AS state, "
    "max(r.jurisdiction_id) AS jurisdiction_id, max(r.jurisdiction_name) AS jurisdiction_name, "
    "max(r.jurisdiction_type) AS jurisdiction_type, max(r.county_geoid) AS county_geoid, "
    "max(j.geoid::text) AS geoid, max(j.latitude) AS latitude, max(j.longitude) AS longitude, "
    + ", ".join(f"({expr})::int AS {name}" for name, expr in _MEETING_COUNTS.items())
    + ", "
    + ", ".join(f"coalesce(sum(r.{f}) FILTER (WHERE {_IN_WINDOW}), 0)::int AS {f}" for f in _SUMMED)
    + f", min(r.meeting_date) FILTER (WHERE {_CONFIRMED}) AS first_meeting_date"
    + f", max(r.meeting_date) FILTER (WHERE {_CONFIRMED}) AS last_meeting_date"
    + f", max(r.last_read_at) FILTER (WHERE {_IN_WINDOW}) AS last_read_at"
    # Whether the place has unit readings at any time: what makes the state available, whatever the period.
    + ", (count(*) FILTER (WHERE r.discussion IN ('confirmed', 'unclear') OR r.summary_comments > 0))::int AS any_time "
    "FROM topic_meeting_reading r "
    "LEFT JOIN jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id "
    "WHERE r.topic_slug = $1 AND r.state_code = $2 "
    "GROUP BY r.place_key "
    "ORDER BY discussion_meetings DESC, r.place_key"
)
"""One topic's (``$1``) meetings in a state (``$2``) added up per place for the period that starts on ``$3`` (null: all
time), with what a map needs to draw each government."""


def _today() -> date:
    return date.today()


def window_start(window: str, today: date) -> date | None:
    """The first day of a period, or None for all time."""
    days = WINDOW_DAYS[window]
    return None if days is None else today - timedelta(days=days)


class TopicUnitReadingsResponse(DataCenterUnitReadingsResponse):
    topic_slug: str = Field(..., description="The topic asked for (curated_topics.query_id).")
    topic_id: int | None = Field(None, description="The topic's id; null when the topic has no unit readings here.")
    window: str = Field(
        DEFAULT_WINDOW,
        description="The period the counts cover, by the day of the meeting: quarter (the past 92 days), year (the "
        "past 366 days) or all (every meeting, including one with no known date).",
    )
    since: date | None = Field(None, description="The first day of the period; null for all time.")


@router.get("/{topic_slug}/unit-readings", response_model=TopicUnitReadingsResponse)
async def topic_unit_readings(
    topic_slug: str,
    state: str = Query(..., description="2-letter state code."),
    window: str = Query(
        DEFAULT_WINDOW,
        description="The period to count, by the day of the meeting: quarter (the default, the past 92 days), year "
        "(the past 366 days) or all.",
    ),
) -> TopicUnitReadingsResponse:
    """
    A state's map numbers for one topic and one period from the unit readings: meetings where the topic came up, and
    public comments about it (for, against, asked a question, no side, unclear), per government.

    The two are separate counts. Comments reported in Open Publica's AI summary have their own line and are never
    added to the public comments. A meeting that matches no county is in ``unplaced`` and in no place. A speaker is
    counted as public only with evidence (an introduction, a chair's call or an opened comment section), and a reading
    below 0.8 is unclear, never neutral. What "for" and "against" mean depends on the topic.

    ``available`` says whether the topic has unit readings in the state at any time. The counts cover ``window`` only:
    a period with no meeting has zero counts and no places.

    Example:
        GET /api/topics/short-term-rentals/unit-readings?state=AL&window=year
    """
    slug = (topic_slug or "").strip().lower()
    if not _SLUG.match(slug):
        raise HTTPException(status_code=400, detail="topic_slug must be a topic slug such as short-term-rentals.")
    code = _state_code(state)
    if not code:
        raise HTTPException(status_code=400, detail="state must be a 2-letter state code.")
    win = (window or "").strip().lower()
    if win not in WINDOW_DAYS:
        raise HTTPException(status_code=400, detail=f"window must be one of {', '.join(WINDOW_DAYS)}.")
    since = window_start(win, _today())
    with tracer.start_as_current_span("topics.unit-readings") as span:
        span.set_attribute("unit_readings.topic_slug", slug)
        span.set_attribute("unit_readings.state_code", code)
        span.set_attribute("unit_readings.window", win)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(TOPIC_MEETING_READING_SQL, slug, code, since)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("unit_readings.relation_missing", True)
            logger.warning("topics: 'topic_meeting_reading' isn't here yet ({}); unavailable", e)
            return TopicUnitReadingsResponse(topic_slug=slug, state_code=code, window=win, since=since)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("topic unit readings error (topic={}, state={}, window={}): {}", slug, code, win, e)
            raise HTTPException(status_code=500, detail="Failed to load topic unit readings")
        any_time = any(int(r["any_time"] or 0) > 0 for r in rows or [])
        shaped = shape_unit_readings(code, rows, any_time=any_time)
        topic_id = next((int(r["topic_id"]) for r in rows or [] if r["topic_id"] is not None), None)
        span.set_attribute("unit_readings.available", shaped.available)
        span.set_attribute("unit_readings.places", len(shaped.by_place))
        return TopicUnitReadingsResponse(topic_slug=slug, topic_id=topic_id, window=win, since=since, **shaped.model_dump())
