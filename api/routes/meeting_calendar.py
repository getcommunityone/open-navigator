"""Add an upcoming meeting to a calendar (#2297, step 2 of the design).

``GET /api/meetings/{meeting_id}/calendar.ics``
    One ``VEVENT`` (``text/calendar``) for a meeting still to come, built by ``core_lib.meeting_calendar``:
    the start time the notice gives in the place's time zone (two hours long, said to be an estimate), or an all-day
    entry when the notice gives only a date. ``SUMMARY`` is the body and title, ``LOCATION`` the venue when the source
    names one, ``URL`` the meeting's source page.

``meeting_id`` is either
    - an ``upcoming_meeting_id`` (32 hex characters): a posted meeting on a place's "Coming up" list, from
      ``public.upcoming_meeting`` (#4571);
    - a ``topic_upcoming_id`` (32 hex characters): an upcoming meeting, hearing or event on a topic page or card, from
      ``public.topic_upcoming``; or
    - an ``event_meeting_id`` (digits): a meeting page, from ``public.event_meeting``. Those carry a date but no time
      or venue, so they are all-day.

A meeting that has already happened, an item that isn't a meeting (a filing deadline, a bill action), or an unknown id
answers 404: Attend is only for a meeting still to come. Design:
``web_docs/docs/development/meeting-actions-and-conversions.md``.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from typing import Any

import asyncpg
from core_lib.meeting_calendar import (
    MeetingCalendarEvent,
    build_ics,
    meeting_time_zone,
    parse_meeting_time,
    state_time_zone,
)
from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import Response
from loguru import logger
from opentelemetry import trace

from api.content_safety import is_unsafe
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api/meetings", tags=["meetings"])
tracer = trace.get_tracer(__name__)

_UPCOMING_ID = re.compile(r"^[0-9a-f]{32}$")
_EVENT_MEETING_ID = re.compile(r"^[1-9][0-9]{0,9}$")
#: event_meeting_id is a Postgres integer.
_INT4_MAX = 2**31 - 1

#: topic_upcoming kinds a person can attend. A deadline or a bill action has no meeting to go to.
ATTENDABLE_KINDS = ("meeting", "hearing", "event")

UPCOMING_SQL = """
    SELECT u.topic_upcoming_id, u.kind, u.item_date, u.item_time, u.body_name, u.title, u.location,
           u.source_url, u.state_code, u.jurisdiction_name
    FROM topic_upcoming u
    WHERE u.topic_upcoming_id = $1::text
      AND u.kind = ANY($2::text[])
      AND u.item_date >= current_date
    LIMIT 1
"""

# A place's posted meeting (#4571). Both ids are md5 hex, so a 32-hex id is looked up here when topic_upcoming has none.
UPCOMING_MEETING_SQL = """
    SELECT u.upcoming_meeting_id AS topic_upcoming_id, 'meeting'::text AS kind, u.meeting_date AS item_date,
           u.meeting_time AS item_time, u.body_name, u.title, u.location, u.source_url, u.state_code,
           u.jurisdiction_name
    FROM upcoming_meeting u
    WHERE u.upcoming_meeting_id = $1::text
      AND u.meeting_date >= current_date
    LIMIT 1
"""

# event_date / meeting_date are text: the date is parsed and checked in Python (``_as_date``), never cast in SQL,
# where a malformed value would raise.
EVENT_MEETING_SQL = """
    SELECT event_meeting_id, body_name, jurisdiction_name, state_code,
           COALESCE(NULLIF(event_date, ''), NULLIF(meeting_date, '')) AS meeting_date
    FROM event_meeting
    WHERE event_meeting_id = $1
    LIMIT 1
"""


def _summary(body: str | None, title: str | None, place: str | None) -> str:
    """The body and the title, without saying the body twice; the place when neither names it."""
    body, title, place = (
        (body or "").strip(),
        (title or "").strip(),
        (place or "").strip(),
    )
    if body and title and body.lower() not in title.lower():
        text = f"{body}: {title}"
    else:
        text = title or body or "Public meeting"
    if place and place.lower() not in text.lower():
        text = f"{text} ({place})"
    return text


def _as_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def _is_upcoming(day: date | None) -> bool:
    """On or after today, where today is the date in the westernmost US zone (UTC-10), so a meeting later today in
    Hawaii still counts."""
    today = (datetime.now(UTC) - timedelta(hours=10)).date()
    return day is not None and day >= today


def event_from_upcoming(row: Any) -> MeetingCalendarEvent | None:
    meeting_date = _as_date(row["item_date"])
    # Unsafe text is never served (#5716): the entry would carry the calendar's own words.
    if not _is_upcoming(meeting_date) or is_unsafe(row["title"], row["body_name"]):
        return None
    return MeetingCalendarEvent(
        meeting_id=row["topic_upcoming_id"],
        meeting_date=meeting_date,
        title=_summary(row["body_name"], row["title"], row["jurisdiction_name"]),
        start_time=parse_meeting_time(row["item_time"]),
        time_zone=meeting_time_zone(row["item_time"], row["state_code"]),
        location=(row["location"] or "").strip() or None,
        source_url=(row["source_url"] or "").strip() or None,
    )


def event_from_event_meeting(row: Any) -> MeetingCalendarEvent | None:
    meeting_date = _as_date(row["meeting_date"])
    if not _is_upcoming(meeting_date):
        return None
    return MeetingCalendarEvent(
        meeting_id=str(row["event_meeting_id"]),
        meeting_date=meeting_date,
        title=_summary(row["body_name"], None, row["jurisdiction_name"]),
        time_zone=state_time_zone(row["state_code"]),
    )


async def _fetch_upcoming_meeting(conn: Any, meeting_id: str) -> Any:
    """The place-list meeting with this id, or None where ``upcoming_meeting`` isn't published yet."""
    try:
        return await conn.fetchrow(UPCOMING_MEETING_SQL, meeting_id)
    except asyncpg.exceptions.UndefinedTableError:
        return None


async def _load(meeting_id: str) -> MeetingCalendarEvent | None:
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        try:
            if _UPCOMING_ID.match(meeting_id):
                row = await conn.fetchrow(
                    UPCOMING_SQL, meeting_id, list(ATTENDABLE_KINDS)
                )
                if row is None:
                    row = await _fetch_upcoming_meeting(conn, meeting_id)
                return event_from_upcoming(row) if row else None
            row = await conn.fetchrow(EVENT_MEETING_SQL, int(meeting_id))
            return event_from_event_meeting(row) if row else None
        except asyncpg.exceptions.UndefinedTableError as err:
            logger.warning("meeting calendar: relation not published: {}", err)
            return None


@router.get(
    "/{meeting_id}/calendar.ics",
    response_class=Response,
    responses={
        200: {
            "content": {"text/calendar": {}},
            "description": "One VEVENT for the meeting",
        }
    },
)
async def meeting_calendar(
    meeting_id: str = Path(
        ...,
        description="upcoming_meeting_id or topic_upcoming_id (32 hex), or event_meeting_id (digits)",
    ),
) -> Response:
    """The meeting as an ``.ics`` file, for "Add to calendar"."""
    is_event_meeting = (
        bool(_EVENT_MEETING_ID.match(meeting_id)) and int(meeting_id) <= _INT4_MAX
    )
    if not (_UPCOMING_ID.match(meeting_id) or is_event_meeting):
        raise HTTPException(
            status_code=400,
            detail="meeting_id must be an upcoming_meeting_id, a topic_upcoming_id or an event_meeting_id",
        )
    with tracer.start_as_current_span("meeting-calendar-ics") as span:
        span.set_attribute("meeting.id", meeting_id)
        try:
            event = await _load(meeting_id)
        except Exception as err:  # noqa: BLE001
            span.record_exception(err)
            logger.error("meeting calendar error for {}: {}", meeting_id, err)
            raise HTTPException(
                status_code=500, detail="Failed to build the calendar entry"
            )
        if event is None:
            raise HTTPException(
                status_code=404, detail=f"No upcoming meeting found for {meeting_id}"
            )
        span.set_attribute("meeting.all_day", event.all_day)
        return Response(
            content=build_ics(event),
            media_type="text/calendar; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="meeting-{meeting_id}.ics"'
            },
        )
