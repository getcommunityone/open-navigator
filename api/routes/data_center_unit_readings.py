"""
Data center unit readings (#3006): a state's map numbers from the unit readings.

``GET /api/data-centers/unit-readings?state=``
    Per government, from ``data_center_place_reading``: the meetings where data centers came up and the public
    comments about them, as two separate counts, plus the comments reported in Open Publica's AI summary on a line of
    their own. A meeting that matches no county is counted in ``unplaced`` and in no place. Counts only: no words and
    no names. A state with no unit readings, or a database without the table, answers 200 with ``available: false``
    and nothing invented.

What the counts mean, and the rules that keep a guess out of them, are in
``web_docs/docs/development/data-center-unit-readings.md``.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.routes.search_postgres import get_db_pool
from api.routes.topic_policy import _state_code

router = APIRouter(prefix="/data-centers", tags=["data-centers"])
tracer = trace.get_tracer(__name__)

#: The counts every row carries, added up for the state's totals.
COUNT_FIELDS = (
    "discussion_meetings",
    "discussion_meetings_youtube",
    "discussion_meetings_openpublica",
    "meetings_unclear",
    "meetings_with_public_comment",
    "public_comments",
    "comments_for",
    "comments_against",
    "comments_question",
    "comments_neutral",
    "comments_unclear",
    "public_questions",
    "passages_role_unknown_or_official",
    "summary_comments",
    "summary_for",
    "summary_against",
    "summary_neutral",
    "summary_unclear",
)

UNPLACED_KEY = "unplaced"

PLACE_READING_SQL = (
    "SELECT r.place_key, r.state, r.jurisdiction_id, r.jurisdiction_name, r.jurisdiction_type, r.county_geoid, "
    "j.geoid::text AS geoid, j.latitude, j.longitude, "
    + ", ".join(f"r.{f}" for f in COUNT_FIELDS)
    + ", r.first_meeting_date, r.last_meeting_date, r.last_read_at "
    "FROM data_center_place_reading r "
    "LEFT JOIN jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id "
    "WHERE r.state_code = $1 "
    "ORDER BY r.discussion_meetings DESC, r.place_key"
)
"""One state's rows of ``data_center_place_reading`` (``$1``), with what a map needs to draw each government."""


class UnitReadingCounts(BaseModel):
    """The counts of one place or state for one topic. The data center route's topic is data centers; the topic
    route (``api.routes.topic_unit_readings``, #3025) names its own."""

    discussion_meetings: int = Field(0, description="Meetings where the topic came up. Each meeting once.")
    discussion_meetings_youtube: int = 0
    discussion_meetings_openpublica: int = 0
    meetings_unclear: int = Field(
        0, description="Meetings where it is not established that the topic came up; not in discussion_meetings."
    )
    meetings_with_public_comment: int = 0
    public_comments: int = Field(
        0, description="Comments by members of the public about the topic: the five comments_* groups added up."
    )
    comments_for: int = 0
    comments_against: int = 0
    comments_question: int = Field(0, description="Public comments with no clear side that asked a question.")
    comments_neutral: int = Field(0, description="Raised concerns or took no position, and asked no question.")
    comments_unclear: int = Field(0, description="Public comments whose side could not be told. Never neutral.")
    public_questions: int = Field(
        0, description="Public comments that ask a question, whatever their side (overlaps for and against)."
    )
    passages_role_unknown_or_official: int = Field(
        0, description="Stretches where the topic came up and the speaker is not established as public."
    )
    summary_comments: int = Field(
        0, description="Comments reported in Open Publica's AI summary. Never part of public_comments."
    )
    summary_for: int = 0
    summary_against: int = 0
    summary_neutral: int = 0
    summary_unclear: int = 0


class UnitReadingPlace(UnitReadingCounts):
    jurisdiction_id: str
    jurisdiction_name: str | None = None
    jurisdiction_type: str | None = None
    geoid: str | None = None
    county_geoid: str | None = Field(None, description="5-digit geoid of the county the government counts toward.")
    latitude: float | None = None
    longitude: float | None = None
    first_meeting_date: date | None = None
    last_meeting_date: date | None = None


class DataCenterUnitReadingsResponse(BaseModel):
    state_code: str | None = None
    state: str | None = None
    available: bool = Field(
        False,
        description="False when the state has no unit readings or the table isn't in this database: the counts are "
        "then absent, not zero, and the map keeps what it drew before.",
    )
    totals: UnitReadingCounts | None = Field(
        None,
        description="The state's counts: every place plus the unplaced meetings. This includes a place where a meeting "
        "only used the words (meetings_unclear), which has no row in by_place. Null when not available.",
    )
    unplaced: UnitReadingCounts | None = Field(
        None,
        description="The state's meetings that match no county, and their comments. In the totals, in no place and in "
        "no county. Null when every meeting is placed.",
    )
    by_place: list[UnitReadingPlace] = Field(
        default_factory=list,
        description="One row per government with at least one meeting where the topic came up. A government whose "
        "meetings could not be confirmed as about the topic is counted in the totals' meetings_unclear only.",
    )
    last_read_at: datetime | None = Field(None, description="When the latest paid reading behind these counts was made.")


def _counts(row: dict[str, Any]) -> dict[str, int]:
    return {f: int(row.get(f) or 0) for f in COUNT_FIELDS}


def shape_unit_readings(
    state_code: str, rows: list[Any] | None, *, any_time: bool | None = None
) -> DataCenterUnitReadingsResponse:
    """The response for one state from its place rows (``data_center_place_reading``, or a topic's rows for a period).
    ``rows`` is None when the table can't be read. A state is available only when some row counts a meeting or a
    comment; a place is listed only when the topic came up at one of its meetings.

    ``any_time`` (#3036) is for rows that count a period: whether the state has unit readings at any time. When it is
    given it decides ``available``, so a period with no meeting answers with zero counts and no places, and is never
    mistaken for a state the readings don't cover."""
    records = [dict(r) for r in rows or []]
    if not records:
        return DataCenterUnitReadingsResponse(state_code=state_code)
    totals = {f: sum(int(r.get(f) or 0) for r in records) for f in COUNT_FIELDS}
    has_readings = (
        any_time
        if any_time is not None
        else totals["discussion_meetings"] + totals["meetings_unclear"] + totals["summary_comments"] > 0
    )
    if not has_readings:
        return DataCenterUnitReadingsResponse(state_code=state_code, state=records[0].get("state"))
    unplaced = next((r for r in records if r["place_key"] == UNPLACED_KEY), None)
    places = [
        UnitReadingPlace(
            jurisdiction_id=str(r["jurisdiction_id"]),
            jurisdiction_name=r.get("jurisdiction_name"),
            jurisdiction_type=r.get("jurisdiction_type"),
            geoid=r.get("geoid"),
            county_geoid=r.get("county_geoid"),
            latitude=float(r["latitude"]) if r.get("latitude") is not None else None,
            longitude=float(r["longitude"]) if r.get("longitude") is not None else None,
            first_meeting_date=r.get("first_meeting_date"),
            last_meeting_date=r.get("last_meeting_date"),
            **_counts(r),
        )
        for r in records
        if r["place_key"] != UNPLACED_KEY and r.get("jurisdiction_id") and int(r.get("discussion_meetings") or 0) > 0
    ]
    read_at = [r["last_read_at"] for r in records if r.get("last_read_at") is not None]
    return DataCenterUnitReadingsResponse(
        state_code=state_code,
        state=records[0].get("state"),
        available=True,
        totals=UnitReadingCounts(**totals),
        unplaced=UnitReadingCounts(**_counts(unplaced)) if unplaced and any(_counts(unplaced).values()) else None,
        by_place=places,
        last_read_at=max(read_at) if read_at else None,
    )


@router.get("/unit-readings", response_model=DataCenterUnitReadingsResponse)
async def data_center_unit_readings(
    state: str = Query(..., description="2-letter state code."),
) -> DataCenterUnitReadingsResponse:
    """
    A state's data center map numbers from the unit readings: meetings where data centers came up, and public
    comments about them (for, against, asked a question, no side, unclear), per government.

    The two are separate counts. Comments reported in Open Publica's AI summary have their own line and are never
    added to the public comments. A meeting that matches no county is in ``unplaced`` and in no place. A speaker is
    counted as public only with evidence (an introduction, a chair's call or an opened comment section), and a reading
    below 0.8 is unclear, never neutral.

    Example:
        GET /api/data-centers/unit-readings?state=AL
    """
    code = _state_code(state)
    if not code:
        raise HTTPException(status_code=400, detail="state must be a 2-letter state code.")
    with tracer.start_as_current_span("data-centers.unit-readings") as span:
        span.set_attribute("unit_readings.state_code", code)
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                rows = await conn.fetch(PLACE_READING_SQL, code)
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError) as e:
            span.set_attribute("unit_readings.relation_missing", True)
            logger.warning("data-centers: 'data_center_place_reading' isn't here yet ({}); unavailable", e)
            return DataCenterUnitReadingsResponse(state_code=code)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("data-centers unit readings error (state={}): {}", code, e)
            raise HTTPException(status_code=500, detail="Failed to load data center unit readings")
        out = shape_unit_readings(code, rows)
        span.set_attribute("unit_readings.available", out.available)
        span.set_attribute("unit_readings.places", len(out.by_place))
        return out
