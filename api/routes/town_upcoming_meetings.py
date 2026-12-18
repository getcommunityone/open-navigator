"""
A town's next public meetings (#4400): ``GET /api/places/{jurisdiction_id}/upcoming-meetings``.

Reads ``public.upcoming_meeting`` (#4571): every posted future meeting we hold for the place, whatever its topic, from
a meeting platform's calendar, a posted agenda or a scheduled livestream, once per place, date and body. Each comes with
the ``upcoming_meeting_id`` that ``GET /api/meetings/{id}/calendar.ics`` turns into a calendar entry, and its agenda link
once one is posted. Where ``upcoming_meeting`` isn't published yet, the list falls back to ``public.topic_upcoming``
(only meetings tied to a topic), as before #4571. A meeting whose title says it was canceled is kept
and marked, so a reader who planned to go learns it is off. An empty list means we hold none, not that none are planned.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.place_scope import clean_place_id, place_by_id
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["meetings"])
tracer = trace.get_tracer(__name__)

# "Canceled" or "Cancelled" in the title. A hearing about a cancellation fee is not canceled.
_CANCELED = re.compile(r"\bcancel+ed\b", re.IGNORECASE)


class UpcomingMeeting(BaseModel):
    upcoming_meeting_id: str = Field(
        ...,
        description="Pass to GET /api/meetings/{id}/calendar.ics for a calendar entry.",
    )
    date: str = Field(..., description="ISO date, in the place's own time zone.")
    time: str | None = Field(
        None,
        description="The start time the notice gives, as written; null when it gives none.",
    )
    body_name: str | None = Field(None, description="The board or council that meets.")
    title: str
    location: str | None = None
    source_url: str | None = Field(
        None,
        description="The agenda, meeting page or livestream the meeting was read from.",
    )
    agenda_url: str | None = Field(
        None, description="The posted agenda; null until one is posted."
    )
    tentative: bool = Field(
        False, description="The date is expected but not yet posted."
    )
    canceled: bool = Field(
        False, description="The notice says the meeting is canceled."
    )


class UpcomingMeetings(BaseModel):
    jurisdiction_id: str
    items: list[UpcomingMeeting] = []
    total: int = Field(
        0, description="Upcoming meetings on record for the place, before the limit."
    )


# The date suffix some calendars add to a title ("Board of Appeals Hearing - 12/17/2026") doesn't make it a new meeting.
_SAME = r"lower(regexp_replace(coalesce(nullif(body_name, ''), title), '\s*-\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$', ''))"

# $1 jurisdiction_id, $2 limit. upcoming_meeting already holds each meeting once per place, date and body (#4571).
UPCOMING_SQL = """
    SELECT upcoming_meeting_id, meeting_date AS item_date, meeting_time AS item_time, body_name, title, location,
           source_url, agenda_url, false AS tentative, count(*) OVER ()::int AS total
    FROM upcoming_meeting
    WHERE jurisdiction_id = $1::text
      AND meeting_date >= current_date
    ORDER BY meeting_date, meeting_time NULLS LAST, body_name, title, upcoming_meeting_id
    LIMIT $2
"""

# Before upcoming_meeting is published: topic_upcoming, which lists a place's meeting once per topic it touches.
# $1 jurisdiction_id, $2 limit.
TOPIC_UPCOMING_SQL = f"""
    WITH one AS (
        SELECT DISTINCT ON (u.item_key)
               u.topic_upcoming_id, u.item_date, u.item_time, u.body_name, u.title, u.location, u.source_url,
               u.source_label, coalesce(u.tentative, false) AS tentative
        FROM topic_upcoming u
        WHERE u.jurisdiction_id = $1::text
          AND u.kind IN ('meeting', 'hearing')
          AND u.item_date >= current_date
        ORDER BY u.item_key, u.topic_upcoming_id
    ), same AS (
        SELECT DISTINCT ON (item_date, {_SAME}) *
        FROM one
        ORDER BY item_date, {_SAME}, (body_name IS NULL OR body_name = ''), item_time NULLS LAST, topic_upcoming_id
    )
    SELECT topic_upcoming_id AS upcoming_meeting_id, item_date, item_time, body_name, title, location, source_url,
           CASE WHEN source_label = 'Agenda' THEN source_url END AS agenda_url, tentative,
           count(*) OVER ()::int AS total
    FROM same
    ORDER BY item_date, item_time NULLS LAST, body_name, title, topic_upcoming_id
    LIMIT $2
"""


def clean_location(text: str | None) -> str | None:
    """A venue as the notice gives it, without a part said twice in a row ("311 Vernon St, 311 Vernon St, Roseville")."""
    parts: list[str] = []
    for part in (text or "").split(","):
        p = part.strip()
        if p and (not parts or parts[-1].lower() != p.lower()):
            parts.append(p)
    return ", ".join(parts) or None


def shape(rows: list[Any]) -> list[UpcomingMeeting]:
    out: list[UpcomingMeeting] = []
    for r in rows:
        day = r["item_date"]
        title = (r["title"] or "").strip() or (r["body_name"] or "Meeting")
        out.append(
            UpcomingMeeting(
                upcoming_meeting_id=r["upcoming_meeting_id"],
                date=day.isoformat() if isinstance(day, date) else str(day),
                time=(str(r["item_time"]).strip() or None) if r["item_time"] else None,
                body_name=(r["body_name"] or "").strip() or None,
                title=title,
                location=clean_location(r["location"]),
                source_url=r["source_url"] or None,
                agenda_url=r["agenda_url"] or None,
                tentative=bool(r["tentative"]),
                canceled=bool(_CANCELED.search(title)),
            )
        )
    return out


async def fetch_upcoming(conn: Any, jurisdiction_id: str, limit: int) -> list[Any]:
    """The place's posted meetings, or its topic-tied ones where ``upcoming_meeting`` isn't published yet."""
    try:
        return await conn.fetch(UPCOMING_SQL, jurisdiction_id, limit)
    except asyncpg.exceptions.UndefinedTableError:
        logger.warning("upcoming_meeting not published; using topic_upcoming")
        return await conn.fetch(TOPIC_UPCOMING_SQL, jurisdiction_id, limit)


@router.get(
    "/places/{jurisdiction_id}/upcoming-meetings", response_model=UpcomingMeetings
)
async def place_upcoming_meetings(
    jurisdiction_id: str = Path(
        ..., description="A jurisdiction_id, or a census geoid."
    ),
    limit: int = Query(10, ge=1, le=50),
) -> UpcomingMeetings:
    """
    One place's next public meetings and hearings, soonest first.

    Example:
        GET /api/places/roseville_0662938/upcoming-meetings?limit=10
    """
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    with tracer.start_as_current_span("town_upcoming_meetings") as span:
        span.set_attribute("town_upcoming_meetings.jurisdiction_id", jid or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await place_by_id(conn, jid)
                if place is None:
                    raise HTTPException(status_code=404, detail="No place matches")
                rows = await fetch_upcoming(conn, place["jurisdiction_id"], limit)
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("town_upcoming_meetings failed: {}", type(e).__name__)
            raise HTTPException(
                status_code=500, detail="Failed to load upcoming meetings"
            ) from None
        span.set_attribute("town_upcoming_meetings.count", len(rows))
        return UpcomingMeetings(
            jurisdiction_id=place["jurisdiction_id"],
            items=shape(rows),
            total=rows[0]["total"] if rows else 0,
        )
