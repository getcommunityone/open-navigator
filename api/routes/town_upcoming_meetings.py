"""
A town's next public meetings (#4400): ``GET /api/places/{jurisdiction_id}/upcoming-meetings``.

Reads ``public.upcoming_meeting`` (#4571): every posted future meeting we hold for the place, whatever its topic, from
a meeting platform's calendar, a posted agenda or a scheduled livestream, once per place, date and body. Each comes with
the ``upcoming_meeting_id`` that ``GET /api/meetings/{id}/calendar.ics`` turns into a calendar entry, and its agenda link
once one is posted. Where ``upcoming_meeting`` isn't published yet, the list falls back to ``public.topic_upcoming``
(only meetings tied to a topic), as before #4571. A meeting whose title says it was canceled is kept
and marked, so a reader who planned to go learns it is off. An empty list means we hold none, not that none are planned.
Unsafe text is never listed (``api/content_safety.py``); as on /meetings, ``total`` still counts the calendar's entry.

What a meeting is about (#5889): ``agenda_items`` are the posted agenda's own words. With no agenda posted,
``last_meeting_items`` are those of the same board's last meeting, with its date. Every list of coming meetings reads both
through ``about``, so one meeting says the same everywhere.
"""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from typing import Any

import asyncpg
from core_lib.privacy.name_shapes import names_somebody
from core_lib.privacy.names import default_redactor
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe
from api.place_scope import clean_place_id, place_by_id
from api.routes.search_postgres import get_db_pool

router = APIRouter(tags=["meetings"])
tracer = trace.get_tracer(__name__)

# "Canceled", "CANCELED_Board Meeting" or "Notice of Cancellation" in the title. A hearing about a cancellation fee is not
# canceled. Every list of coming meetings reads this one rule.
CANCELED = re.compile(r"(?<![a-z])cancel+ed(?![a-z])|\bnotice of (?:meeting )?cancel+ation\b", re.IGNORECASE)


class MeetingAbout(BaseModel):
    """What a coming meeting is about, in the agenda's own words."""

    agenda_items: list[str] = Field(
        default_factory=list,
        description="Up to three items of the posted agenda, picked by rules; empty when none is posted or none could be told apart.",
    )
    last_meeting_date: str | None = Field(
        None,
        description="ISO date of the same board's last meeting, given with last_meeting_items while no agenda is posted.",
    )
    last_meeting_items: list[str] = Field(
        default_factory=list,
        description="Up to three items of that last meeting's agenda, not of the coming one.",
    )


class UpcomingMeeting(MeetingAbout):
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


class MeetingParticipation(BaseModel):
    meetings_page_url: str | None = None
    meeting_notice_url: str | None = None
    in_person_instructions: str | None = None
    venue_address: str | None = None
    parking_instructions: str | None = None
    written_comment_accepted: bool | None = None
    written_comment_email: str | None = None
    written_comment_url: str | None = None
    written_comment_instructions: str | None = None
    supplemental_info_instructions: str | None = None
    public_comment_rules: str | None = None
    broadcast_info: str | None = None
    facebook_url: str | None = None
    youtube_url: str | None = None
    source_url: str
    checked_date: str


class MeetingParticipationResponse(BaseModel):
    available: bool = False
    jurisdiction_id: str
    participation: MeetingParticipation | None = None
    note: str | None = None


class UpcomingMeetings(BaseModel):
    jurisdiction_id: str
    items: list[UpcomingMeeting] = []
    total: int = Field(
        0, description="Upcoming meetings on record for the place, before the limit."
    )
    participation: MeetingParticipation | None = Field(
        None,
        description="Official instructions for attending in person or submitting written comments, when on record.",
    )


# The date suffix some calendars add to a title ("Board of Appeals Hearing - 12/17/2026") doesn't make it a new meeting.
_SAME = r"lower(regexp_replace(coalesce(nullif(body_name, ''), title), '\s*-\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$', ''))"

# A meeting still to come, and the order of one place's list. /meetings (upcoming_meetings.py, #5596) counts and orders by
# the same two, so a town's total and its rows are the same there as here.
COMING = "meeting_date >= current_date"
IN_ORDER = "meeting_date, meeting_time NULLS LAST, body_name, title, upcoming_meeting_id"

# The columns ``about`` reads, and what stands for them where upcoming_meeting was published before #5889.
ABOUT = "agenda_items, last_meeting_date, last_meeting_items"
_NO_ABOUT = "NULL::text[] AS agenda_items, NULL::date AS last_meeting_date, NULL::text[] AS last_meeting_items"

# $1 jurisdiction_id, $2 limit. upcoming_meeting already holds each meeting once per place, date and body (#4571).
UPCOMING_SQL = f"""
    SELECT upcoming_meeting_id, meeting_date AS item_date, meeting_time AS item_time, body_name, title, location,
           source_url, agenda_url, false AS tentative, {ABOUT}, count(*) OVER ()::int AS total
    FROM upcoming_meeting
    WHERE jurisdiction_id = $1::text
      AND {COMING}
    ORDER BY {IN_ORDER}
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


def _iso(day: Any) -> str:
    return day.isoformat() if isinstance(day, date) else str(day)


@lru_cache(maxsize=20_000)
def _servable(item: str) -> bool:
    """Safe to show, with no person's name or home address in it. The items are picked by the same rules; this stands
    behind them, for a row picked before a rule was added."""
    return not is_unsafe(item) and not names_somebody(item) and default_redactor().redact(item) == item


def about(r: Any) -> dict[str, Any]:
    """The ``MeetingAbout`` fields of a row. An item we can't serve is left out; a last meeting with none left isn't mentioned."""
    items = [i for i in r.get("agenda_items") or [] if _servable(i)]
    last = [i for i in r.get("last_meeting_items") or [] if _servable(i)]
    day = r.get("last_meeting_date")
    if r["agenda_url"] or not last or not day:
        return {"agenda_items": items, "last_meeting_date": None, "last_meeting_items": []}
    return {"agenda_items": items, "last_meeting_date": _iso(day), "last_meeting_items": last}


def shape(rows: list[Any]) -> list[UpcomingMeeting]:
    out: list[UpcomingMeeting] = []
    for r in rows:
        title = (r["title"] or "").strip() or (r["body_name"] or "Meeting")
        out.append(
            UpcomingMeeting(
                upcoming_meeting_id=r["upcoming_meeting_id"],
                date=_iso(r["item_date"]),
                time=(str(r["item_time"]).strip() or None) if r["item_time"] else None,
                body_name=(r["body_name"] or "").strip() or None,
                title=title,
                location=clean_location(r["location"]),
                source_url=r["source_url"] or None,
                agenda_url=r["agenda_url"] or None,
                tentative=bool(r["tentative"]),
                canceled=bool(CANCELED.search(title)),
                **about(r),
            )
        )
    return out


PARTICIPATION_SQL = """
    SELECT meetings_page_url, meeting_notice_url, in_person_instructions, venue_address,
           parking_instructions, written_comment_accepted, written_comment_email,
           written_comment_url, written_comment_instructions, supplemental_info_instructions,
           public_comment_rules, broadcast_info, facebook_url, youtube_url, source_url, checked_date
    FROM meeting_participation
    WHERE jurisdiction_id = $1::text
    LIMIT 1
"""


def shape_participation(row: Any) -> MeetingParticipation | None:
    if row is None:
        return None
    checked = row["checked_date"]
    return MeetingParticipation(
        meetings_page_url=row["meetings_page_url"] or None,
        meeting_notice_url=row["meeting_notice_url"] or None,
        in_person_instructions=row["in_person_instructions"] or None,
        venue_address=row["venue_address"] or None,
        parking_instructions=row["parking_instructions"] or None,
        written_comment_accepted=row["written_comment_accepted"],
        written_comment_email=row["written_comment_email"] or None,
        written_comment_url=row["written_comment_url"] or None,
        written_comment_instructions=row["written_comment_instructions"] or None,
        supplemental_info_instructions=row["supplemental_info_instructions"] or None,
        public_comment_rules=row["public_comment_rules"] or None,
        broadcast_info=row["broadcast_info"] or None,
        facebook_url=row["facebook_url"] or None,
        youtube_url=row["youtube_url"] or None,
        source_url=row["source_url"],
        checked_date=checked.isoformat() if isinstance(checked, date) else str(checked),
    )


async def fetch_participation(conn: Any, jurisdiction_id: str) -> tuple[bool, MeetingParticipation | None]:
    """Return (available, participation). available is False when meeting_participation isn't published yet."""
    try:
        row = await conn.fetchrow(PARTICIPATION_SQL, jurisdiction_id)
    except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.UndefinedColumnError):
        return False, None
    return True, shape_participation(row)


async def fetch_about(conn: Any, sql: str, *params: Any) -> list[Any]:
    """The rows of a query on ``upcoming_meeting`` that selects ``ABOUT``."""
    try:
        return await conn.fetch(sql, *params)
    except asyncpg.exceptions.UndefinedColumnError:
        logger.warning("upcoming_meeting has no agenda items yet")
        return await conn.fetch(sql.replace(ABOUT, _NO_ABOUT), *params)


async def fetch_upcoming(conn: Any, jurisdiction_id: str, limit: int) -> list[Any]:
    """The place's posted meetings, or its topic-tied ones where ``upcoming_meeting`` isn't published yet."""
    try:
        return await fetch_about(conn, UPCOMING_SQL, jurisdiction_id, limit)
    except asyncpg.exceptions.UndefinedTableError:
        logger.warning("upcoming_meeting not published; using topic_upcoming")
        return await conn.fetch(TOPIC_UPCOMING_SQL, jurisdiction_id, limit)


@router.get(
    "/places/{jurisdiction_id}/meeting-participation",
    response_model=MeetingParticipationResponse,
)
async def place_meeting_participation(
    jurisdiction_id: str = Path(
        ..., description="A jurisdiction_id, or a census geoid."
    ),
) -> MeetingParticipationResponse:
    """
    Official in-person attendance, parking, and advance written-comment instructions for a place's public meetings.
    """
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    with tracer.start_as_current_span("meeting_participation") as span:
        span.set_attribute("meeting_participation.jurisdiction_id", jid or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                place = await place_by_id(conn, jid)
                if place is None:
                    raise HTTPException(status_code=404, detail="No place matches")
                available, participation = await fetch_participation(
                    conn, place["jurisdiction_id"]
                )
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("meeting_participation failed: {}", type(e).__name__)
            raise HTTPException(
                status_code=500, detail="Failed to load meeting participation instructions"
            ) from None
        note = None
        if not available:
            note = "Meeting participation instructions are not published yet."
        elif participation is None:
            note = "No checked meeting participation instructions are on record for this place yet."
        return MeetingParticipationResponse(
            available=available,
            jurisdiction_id=place["jurisdiction_id"],
            participation=participation,
            note=note,
        )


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
                _, participation = await fetch_participation(conn, place["jurisdiction_id"])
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
            items=shape([r for r in rows if not is_unsafe(r["title"], r["body_name"])]),
            total=rows[0]["total"] if rows else 0,
            participation=participation,
        )
