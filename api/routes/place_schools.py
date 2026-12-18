"""
A town's schools and older recordings (#4221): ``GET /api/places/{jurisdiction_id}/schools`` and ``.../recordings``.

Schools come from ``public.public_school`` (the NCES directory of open public schools). Recordings come from
``public.meeting_body_type``, which has every meeting recording with its place and date, however old: the Meetings page's
"latest meetings" list only reaches back 180 days for a meeting nobody has analysed, so a school board recorded last year
looked as if it had none.

A school channel also posts choirs, podcasts and award nights. A district's recording is listed only when its title names a
board or committee meeting, and it is shown by what kind of meeting it was, never by its title, so no student can be
named (AGENTS.md, "Minors and students").
"""

from __future__ import annotations

from datetime import date
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id, place_by_id
from api.routes.search_postgres import get_db_pool
from api.student_events import not_student_event

router = APIRouter(prefix="/places", tags=["places"])
tracer = trace.get_tracer(__name__)

_MISSING = (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError)


class School(BaseModel):
    ncessch: str = Field(..., description="NCES school id.")
    name: str
    school_type: str | None = None
    is_charter: bool | None = None
    district_name: str | None = Field(None, description="The district or other operator that runs it.")
    school_district_jurisdiction_id: str | None = Field(None, description="The district's page; null when it has none.")
    address: str | None = None
    city: str | None = None
    zip: str | None = None
    phone: str | None = None
    website_url: str | None = None


class SchoolDistrict(BaseModel):
    jurisdiction_id: str
    name: str
    website_url: str | None = None
    schools: int = Field(..., description="Its open schools in this list.")
    meetings: int = Field(0, description="Its board and committee meetings we hold a recording of.")
    last_meeting_date: date | None = None


class PlaceSchools(BaseModel):
    total: int = Field(0, description="Open public schools here.")
    districts: list[SchoolDistrict] = []
    schools: list[School] = []
    school_year: str | None = Field(None, description="The directory's school year, for example '2024-2025'.")


class Recording(BaseModel):
    video_id: str
    title: str = Field(..., description="The meeting's title; for a school district, only the kind of meeting.")
    meeting_date: date | None = None


class PlaceRecordings(BaseModel):
    recordings: list[Recording] = []
    total: int = 0


# A title that names a sitting of a board or committee, not just a school or a subject with one of those words in it.
_SITTING = r"\y(meetings?|sessions?|hearings?|workshops?)\y"
_BODY = r"\y(board|boe|trustees|committee|council|commission)\y"


def recording_filter(alias: str, *, district: bool) -> str:
    """SQL: the rows of ``meeting_body_type`` that are public meetings we may list."""
    sql = f"{alias}.body_type IS NOT NULL AND ({alias}.meeting_date IS NULL OR {alias}.meeting_date <= current_date)"
    sql += f" AND {not_student_event(alias, 'body_name')}"
    if district:
        sql += f" AND {alias}.body_name ~* '{_SITTING}' AND {alias}.body_name ~* '{_BODY}'"
    return sql


def recording_title(row: Any, *, district: bool) -> str:
    """What to call a recording. A district's title is never shown: it can name a student."""
    if district:
        return "Committee meeting" if row["body_type"] == "committee" else "School board meeting"
    return (row["body_name"] or "").strip() or row["body_type_label"] or "Public meeting"


# The column of public_school that holds a place of each kind.
_SCOPE = {
    "city": "jurisdiction_id",
    "town": "jurisdiction_id",
    "county": "county_jurisdiction_id",
    "school_district": "school_district_jurisdiction_id",
}

_DISTRICT_SQL = f"""
    SELECT j.jurisdiction_id, j.name, j.website_url, count(m.video_id) AS meetings, max(m.meeting_date) AS last_meeting_date
    FROM jurisdictions j
    LEFT JOIN meeting_body_type m ON m.jurisdiction_id = j.jurisdiction_id
        AND m.video_id ~ '^[A-Za-z0-9_-]{{11}}$' AND {recording_filter("m", district=True)}
    WHERE j.jurisdiction_id = ANY($1::text[])
    GROUP BY 1, 2, 3
"""


async def _place(conn: Any, jurisdiction_id: str) -> Any:
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    row = await place_by_id(conn, jid)
    if row is None:
        raise HTTPException(status_code=404, detail="No place matches")
    return row


@router.get("/{jurisdiction_id}/schools", response_model=PlaceSchools)
async def place_schools(
    jurisdiction_id: str = Path(..., description="A jurisdiction_id, or a census geoid."),
    summary: bool = Query(False, description="Only the total, for a page deciding whether to show a Schools tab."),
) -> PlaceSchools:
    """
    The open public schools with an address in a city or town, in a county, or run by a school district, and the districts
    that run them.

    Example:
        GET /api/places/tuscaloosa_0177256/schools
    """
    with tracer.start_as_current_span("places.schools") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await _place(conn, jurisdiction_id)
                span.set_attribute("places.jurisdiction_id", place["jurisdiction_id"])
                column = _SCOPE.get(place["jurisdiction_type"])
                if column is None:
                    return PlaceSchools()
                try:
                    if summary:
                        sql = f"SELECT count(*) FROM public_school WHERE {column} = $1"
                        return PlaceSchools(total=await conn.fetchval(sql, place["jurisdiction_id"]) or 0)
                    rows = await conn.fetch(
                        "SELECT ncessch, name, school_type, is_charter, district_name, school_district_jurisdiction_id, "
                        "address, city, zip, phone, website_url, school_year_start "
                        f"FROM public_school WHERE {column} = $1 ORDER BY lower(name), ncessch",
                        place["jurisdiction_id"],
                    )
                    per: dict[str, int] = {}
                    for r in rows:
                        if d := r["school_district_jurisdiction_id"]:
                            per[d] = per.get(d, 0) + 1
                    districts = await conn.fetch(_DISTRICT_SQL, list(per)) if per else []
                except _MISSING as e:
                    logger.warning("places.schools: public_school isn't published here yet ({})", e)
                    return PlaceSchools()
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("places.schools failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load schools") from None
    year = max((r["school_year_start"] for r in rows if r["school_year_start"]), default=None)
    return PlaceSchools(
        total=len(rows),
        districts=sorted(
            (SchoolDistrict(**dict(d), schools=per[d["jurisdiction_id"]]) for d in districts),
            key=lambda d: (-d.schools, d.name),
        ),
        schools=[School(**{k: v for k, v in dict(r).items() if k != "school_year_start"}) for r in rows],
        school_year=f"{year}-{year + 1}" if year else None,
    )


@router.get("/{jurisdiction_id}/recordings", response_model=PlaceRecordings)
async def place_recordings(
    jurisdiction_id: str = Path(..., description="A jurisdiction_id, or a census geoid."),
    limit: int = Query(20, ge=1, le=200),
) -> PlaceRecordings:
    """
    Every public meeting of one place we hold a recording of, newest first, however old.

    Example:
        GET /api/places/tuscaloosa_city_school_district_0103360/recordings
    """
    with tracer.start_as_current_span("places.recordings") as span:
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await _place(conn, jurisdiction_id)
                span.set_attribute("places.jurisdiction_id", place["jurisdiction_id"])
                district = place["jurisdiction_type"] == "school_district"
                try:
                    rows = await conn.fetch(
                        "SELECT m.video_id, m.body_type, m.body_type_label, m.body_name, m.meeting_date, count(*) OVER () AS total "
                        f"FROM meeting_body_type m WHERE m.jurisdiction_id = $1 AND {recording_filter('m', district=district)} "
                        "AND m.video_id ~ '^[A-Za-z0-9_-]{11}$' "
                        "ORDER BY m.meeting_date DESC NULLS LAST, m.video_id LIMIT $2",
                        place["jurisdiction_id"], limit,
                    )  # fmt: skip
                except _MISSING as e:
                    logger.warning("places.recordings: meeting_body_type isn't published here yet ({})", e)
                    rows = []
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("places.recordings failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load recordings") from None
    return PlaceRecordings(
        recordings=[
            Recording(video_id=r["video_id"], title=recording_title(r, district=district), meeting_date=r["meeting_date"])
            for r in rows
        ],
        total=rows[0]["total"] if rows else 0,
    )
