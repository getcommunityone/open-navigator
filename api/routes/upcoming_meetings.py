"""
Every public meeting still to come, for the country, a state or one town (#5596): ``GET /api/meetings/upcoming``.

The Coming up list of /meetings. It reads ``public.upcoming_meeting`` by the town page's own rules
(``town_upcoming_meetings``): the same rows count, in the same order for one town, and the same notice marks a meeting
canceled. So a town's ``total`` here is the number on its Meetings tab.

Two things differ, as they do beside Home's feed (``next_meetings``): an entry that is no meeting ("City Offices CLOSED",
a news release) isn't listed, though the total counts it as the town's page does, and a title loses what the calendar's own
software added to it. Unsafe text is never listed (``api/content_safety.py``).

On a day when a busy town has several meetings, every place shows its first one before any place shows its second.
"""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field

from api.content_safety import is_unsafe
from api.place_scope import clean_place_id
from api.privacy_redaction import redact_response
from api.routes.next_meetings import NOT_A_MEETING, UNTITLED, plain_title
from api.routes.search_postgres import (
    STATE_NAME_TO_CODE,
    get_db_pool,
    normalize_state_input,
)
from api.routes.town_upcoming_meetings import (
    ABOUT,
    COMING,
    IN_ORDER,
    UpcomingMeeting,
    fetch_about,
    shape,
)

router = APIRouter(prefix="/meetings", tags=["meetings"])
tracer = trace.get_tracer(__name__)


class PlacedMeeting(UpcomingMeeting):
    """A town's coming meeting, with the town."""

    jurisdiction_id: str = Field(..., description="The place's page is /jurisdiction/{jurisdiction_id}.")
    jurisdiction_name: str
    state_code: str | None = None
    state: str | None = None


class ComingMeetings(BaseModel):
    items: list[PlacedMeeting] = []
    total: int = Field(0, description="Every meeting from today on that we hold for the scope, before the limit.")


# $1 state_code or null, $2 jurisdiction_id or null.
_SCOPE = f"{COMING} AND ($1::text IS NULL OR state_code = $1::text) AND ($2::text IS NULL OR jurisdiction_id = $2::text)"

TOTAL_SQL = f"SELECT count(*)::int FROM upcoming_meeting WHERE {_SCOPE}"

_LISTED = f"{_SCOPE} AND (coalesce(title, '') || ' ' || coalesce(body_name, '')) !~* $3"

# $3 what is no meeting, $4 limit, $5 offset. ``nth``: the place's first, second… meeting of the day. Only the days the
# page reaches are ranked: the last one is the day of its last row.
LIST_SQL = f"""
    SELECT upcoming_meeting_id, meeting_date AS item_date, meeting_time AS item_time, body_name, title, location,
           source_url, agenda_url, false AS tentative, {ABOUT}, jurisdiction_id, jurisdiction_name, state_code, state
    FROM (
        SELECT *, row_number() OVER (PARTITION BY jurisdiction_id, meeting_date ORDER BY {IN_ORDER}) AS nth
        FROM upcoming_meeting
        WHERE {_LISTED}
          AND meeting_date <= coalesce(
              (SELECT meeting_date FROM upcoming_meeting WHERE {_LISTED} ORDER BY meeting_date LIMIT 1 OFFSET $4::int + $5::int - 1),
              'infinity'::date)
    ) u
    ORDER BY meeting_date, nth, meeting_time NULLS LAST, body_name, title, upcoming_meeting_id
    LIMIT $4::int OFFSET $5::int
"""

# Some calendars give the start time only in the title ("Dec 29, 2026 3:00 PM"), which ``plain_title`` takes off.
_CLOCK = re.compile(r"\b\d{1,2}:\d{2}\s*[ap]\.?m\b\.?", re.IGNORECASE)

# The one pattern for "no meeting", in the database's own spelling of a word's edge.
_NO_MEETING = NOT_A_MEETING.pattern.replace(r"\b", r"\y")


def placed(rows: list[Any]) -> list[PlacedMeeting]:
    safe = [r for r in rows if not is_unsafe(r["title"], r["body_name"])]
    out: list[PlacedMeeting] = []
    # ``shape`` reads the canceled mark off the notice's own title, before the title is made plain.
    for r, m in zip(safe, shape(safe), strict=True):
        clock = _CLOCK.search(m.title)
        said = {"title": plain_title(r["title"], m.body_name) or UNTITLED, "time": m.time or (clock[0] if clock else None)}
        out.append(
            PlacedMeeting(
                **(m.model_dump() | said),
                jurisdiction_id=r["jurisdiction_id"],
                jurisdiction_name=(r["jurisdiction_name"] or "").strip(),
                state_code=r["state_code"],
                state=r["state"],
            )
        )
    return out


@router.get("/upcoming", response_model=ComingMeetings)
async def coming_meetings(
    state: str | None = Query(None, description="Two-letter code or full name; every state when left out."),
    jurisdiction_id: str | None = Query(None, description="One place, by its exact id; its total is the one on its Meetings tab."),
    limit: int = Query(5, ge=1, le=50),
    offset: int = Query(0, ge=0),
) -> ComingMeetings:
    """
    Public meetings from today on, soonest first.

    ``total`` can be a little more than the list holds: it counts every entry on the calendars, as a town's page does.

    Examples:
        GET /api/meetings/upcoming?state=AL&limit=5
        GET /api/meetings/upcoming?limit=20&offset=5
    """
    code = normalize_state_input(state) if state and state.strip() else None
    if code and code not in STATE_NAME_TO_CODE.values():
        raise HTTPException(status_code=422, detail="state must be a two-letter code or a state's name")
    try:
        jid = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    with tracer.start_as_current_span("meetings-upcoming") as span:
        span.set_attribute("meetings_upcoming.state_code", code or "")
        span.set_attribute("meetings_upcoming.jurisdiction_id", jid or "")
        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                total = int(await conn.fetchval(TOTAL_SQL, code, jid) or 0)
                rows = await fetch_about(conn, LIST_SQL, code, jid, _NO_MEETING, limit, offset) if total > offset else []
        except Exception as e:  # noqa: BLE001 — a clean 500, never the SQL
            span.record_exception(e)
            logger.error("Coming meetings query failed: {}", type(e).__name__)
            raise HTTPException(status_code=500, detail="Failed to load the coming meetings") from None
        items = placed(rows)
        span.set_attribute("meetings_upcoming.count", len(items))
        # ``location`` is the posted place of a public meeting, as the town's page gives it: the filter would take out every
        # city hall's street address.
        return await redact_response(ComingMeetings(items=items, total=total), ("title",))
