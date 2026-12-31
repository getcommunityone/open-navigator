"""
The next public meetings beside Home's feed (#5566): ``GET /api/meetings/next``.

It was at ``/api/meetings/upcoming`` until #5596, which gives that address to the whole list behind /meetings
(``upcoming_meetings.py``).

Reads ``public.upcoming_meeting``. With a ``jurisdiction_id`` it lists that place's next meetings through the same query
as the town page (``town_upcoming_meetings.fetch_upcoming``), so ``total`` is the number the town page shows. Without
one, for the country or a state, it lists a few whose agenda is posted, soonest first and one per place: a sample of
what is coming, so it gives no total. Those whose agenda says what they are about in the next two weeks are taken first (#5889).

A calendar's title is copied text. ``plain_title`` takes off what the calendar's own software added ("Name, ",
"on 2027-01-04 5:00 PM", a Zoom number). An entry that is no meeting ("Possible Quorum", "Offices closed", a news release)
is left out, and so is unsafe text (``api/content_safety.py``). Away from a town's own list, one that was canceled or has no
title is left out too; a town keeps it, marked.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe
from api.place_scope import clean_place_id, place_by_id
from api.privacy_redaction import redact_response
from api.routes.search_postgres import get_db_pool, normalize_state_input
from api.routes.town_upcoming_meetings import (
    ABOUT,
    CANCELED,
    MeetingAbout,
    about,
    fetch_about,
    fetch_upcoming,
)

router = APIRouter(prefix="/meetings", tags=["meetings"])
tracer = trace.get_tracer(__name__)

UNTITLED = "Public meeting"


class NextMeeting(MeetingAbout):
    upcoming_meeting_id: str
    jurisdiction_id: str | None = Field(None, description="The place's page is /jurisdiction/{jurisdiction_id}.")
    place_name: str
    state_code: str | None = None
    title: str = Field(..., description="The board or council, or the notice's title, in plain words.")
    meeting_date: str = Field(..., description="ISO date, in the place's own time zone.")
    start_time: str | None = Field(None, description="As the notice writes it; null when it gives none.")
    agenda_url: str | None = Field(None, description="The posted agenda; null until one is posted.")
    canceled: bool = Field(False, description="The notice says the meeting is canceled.")


class NextMeetings(BaseModel):
    items: list[NextMeeting] = []
    total: int | None = Field(
        None, description="With jurisdiction_id: every upcoming meeting we hold for the place, as its page counts them. "
                          "Null for the country or a state, where the list is only a few of them."
    )


# $1 state_code or null, $2 rows to read. Most agendas come with no title at all, and those are not listed. A few rows
# a place are enough, as one is shown: without that limit a busy place's rows crowd out every other place. A meeting that
# says what it is about goes first, but only within two weeks: one in March isn't "next".
_SAYS_LITTLE = "(agenda_items IS NULL OR item_date > current_date + 14)"
WITH_AGENDA_SQL = f"""
    SELECT * FROM (
        SELECT *, row_number() OVER (PARTITION BY jurisdiction_id
                                     ORDER BY {_SAYS_LITTLE}, item_date, (item_time IS NULL),
                                              upcoming_meeting_id) AS nth
        FROM (
            SELECT upcoming_meeting_id, jurisdiction_id, jurisdiction_name AS place_name, state_code,
                   meeting_date AS item_date, meeting_time AS item_time, body_name, title, agenda_url, {ABOUT}
            FROM upcoming_meeting
            WHERE meeting_date >= current_date
              AND agenda_url IS NOT NULL
              AND coalesce(title, '') <> ''
              AND coalesce(jurisdiction_name, '') <> ''
              AND ($1::text IS NULL OR state_code = $1::text)
        ) m
    ) u
    WHERE nth <= 5
    ORDER BY {_SAYS_LITTLE}, item_date, (item_time IS NULL), jurisdiction_id, upcoming_meeting_id
    LIMIT $2
"""

# Not a public meeting of its own: a social event some members may attend, the opening of sealed bids, a day the offices
# are closed, a news item on the same calendar, or an entry the calendar's own staff made to try it out.
NOT_A_MEETING = re.compile(
    r"\bquorum\b|\bbid openings?\b|\boffices? (?:are |will be )?(?:- )?closed\b|^\W*holiday\b|\b(?:news|press) release\b|\bbreakfast\b"
    r"|\bdo not use\b",
    re.IGNORECASE,
)
_LABELS = re.compile(r"^(?:(?:meetn?i?ng )?name|meetn?i?ng|event)\s*,\s*", re.IGNORECASE)
_WHEN = re.compile(
    r"\s*[-–,]?\s*\b(?:on\s+)?(?:\d{4}-\d{2}-\d{2}|\d{1,2}([/.-])\d{1,2}\1\d{2,4}"
    r"|(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4})"
    r"(?:\s+\d{1,2}:\d{2}\s*(?:[ap]\.?m\.?)?)?",
    re.IGNORECASE,
)
# The words of a calendar's own button or entry kind, which name no meeting.
_SAYS_NOTHING = {"general", "view details", "details", "one time event"}
_EXTRA = re.compile(r"\s*[-–(]?\s*\b(?:zoom meeting id[\d\s]*|not streamed)\)?", re.IGNORECASE)


def plain_title(title: str | None, body_name: str | None = None) -> str | None:
    """The meeting's title without what a calendar added to it, else its board's name; None when neither says anything."""
    for text in (title, body_name):
        t = _LABELS.sub("", " ".join((text or "").split()))
        t = _EXTRA.sub("", _WHEN.sub("", t))
        t = t.strip(" ,.-–")
        if re.search(r"[^\W\d_]{3}", t) and t.lower() not in _SAYS_NOTHING:
            return t
    return None


def shape(rows: list[Any], place: Any = None) -> list[NextMeeting]:
    """The rows a reader is shown, each meeting once. ``place``: the town they belong to; without it, one per place and none
    canceled."""
    out: list[NextMeeting] = []
    places: set[str] = set()
    seen: set[tuple[Any, str]] = set()
    for r in rows:
        if is_unsafe(r["title"], r["body_name"]):
            continue
        said = f"{r['title'] or ''} {r['body_name'] or ''}"
        canceled = bool(CANCELED.search(said))
        title = plain_title(r["title"], r["body_name"])
        home = place or r
        day = r["item_date"]
        if NOT_A_MEETING.search(said):
            continue
        if place is None:
            if canceled or title is None or home["jurisdiction_id"] in places:
                continue
            places.add(home["jurisdiction_id"])
        else:
            # Two calendars list one meeting, one with its time and one without. The one with a time comes first.
            same = (day, (title or UNTITLED).casefold())
            if same in seen:
                continue
            seen.add(same)
        out.append(
            NextMeeting(
                upcoming_meeting_id=r["upcoming_meeting_id"],
                jurisdiction_id=home["jurisdiction_id"],
                place_name=home["name"] if place else r["place_name"],
                state_code=home["state_code"],
                title=title or UNTITLED,
                meeting_date=day.isoformat() if isinstance(day, date) else str(day),
                start_time=(str(r["item_time"]).strip() or None) if r["item_time"] else None,
                agenda_url=r["agenda_url"] or None,
                canceled=canceled,
                **about(r),
            )
        )
    return out


@router.get("/next", response_model=NextMeetings)
async def next_meetings(
    limit: int = Query(3, ge=1, le=20),
    state_code: str | None = Query(None, description="Two-letter code or full name; ignored with jurisdiction_id."),
    jurisdiction_id: str | None = Query(None, description="One place's own meetings: a jurisdiction_id, or a census geoid."),
) -> NextMeetings:
    """
    The next public meetings, soonest first.

    Examples:
        GET /api/meetings/next?limit=3
        GET /api/meetings/next?state_code=AL
        GET /api/meetings/next?jurisdiction_id=tuscaloosa_0177256
    """
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    state = normalize_state_input(state_code) if state_code and state_code.strip() else None
    with tracer.start_as_current_span("meetings-next") as span:
        span.set_attribute("meetings_upcoming.jurisdiction_id", jid or "")
        span.set_attribute("meetings_upcoming.state_code", state or "")
        total: int | None = None
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if jid:
                    place = await place_by_id(conn, jid)
                    if place is None:
                        raise HTTPException(status_code=404, detail="No place matches")
                    rows = await fetch_upcoming(conn, place["jurisdiction_id"], limit * 5)
                    total = rows[0]["total"] if rows else 0
                    items = shape(rows, place)[:limit]
                else:
                    # Some rows are left out, here as for a town, so more are read than are shown.
                    items = shape(await fetch_about(conn, WITH_AGENDA_SQL, state, limit * 20))[:limit]
                    items.sort(key=lambda m: m.meeting_date)
        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 — a clean 500, never the SQL
            span.record_exception(e)
            logger.error("Upcoming meetings query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to load upcoming meetings") from None
        span.set_attribute("meetings_upcoming.count", len(items))
        return await redact_response(NextMeetings(items=items, total=total), ("title",))
