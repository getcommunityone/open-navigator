"""Meetings <-> the state bills they name (#1072), read from ``public.meeting_bill_link`` (#1314).

A link exists only when a record of the meeting writes the bill's number (transcript, decision, agenda, minutes or
the AI analysis's legislation number) in the same state and the meeting year's session; the rule and the counts are in
``web_docs/docs/development/meeting-bill-links.md``. Every row carries ``match_text``: a verbatim excerpt with the
reference in ``<mark>``, which the pages render with ``highlightSnippet``. Excerpts are meeting text, so the response
goes through ``redact_response`` (private speakers' names become "First L.").

- ``GET /api/bills/{bill_uid}/meetings``: the meetings that named one bill, newest first (the bill page's
  "Discussed at meetings").
- ``GET /api/meetings/{video_id}/bills``: the bills one meeting recording names (the decision page's
  "Bills mentioned").
- ``GET /api/meeting/{event_meeting_id}/bills``: the same for an analyzed meeting, adding the bills its agenda and
  minutes name (the meeting page's "Bills mentioned").

When the mart is missing (not yet published to that database) the response says ``available: false`` with no rows,
rather than an error or a guess.
"""
from __future__ import annotations

import re
from typing import Any

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.privacy_redaction import TEXT_FIELDS, redact_response
from api.routes.search_postgres import get_db_pool

router = APIRouter(prefix="/api", tags=["bills"])
tracer = trace.get_tracer(__name__)

_BILL_UID = re.compile(r"^[0-9a-f]{32}$")
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")


class BillMeeting(BaseModel):
    """One meeting that named the bill, with the words that name it."""

    meeting_bill_link_id: str
    video_id: str | None = None
    event_meeting_id: int | None = None
    meeting_date: str
    jurisdiction_name: str | None = None
    state_code: str
    state: str | None = None
    match_method: str
    match_methods: list[str] = []
    match_text: str
    start_seconds: float | None = None
    url: str


class BillMeetings(BaseModel):
    bill_uid: str
    available: bool = True
    total: int = 0
    meetings: list[BillMeeting] = []


class MeetingBill(BaseModel):
    """One state bill a meeting named, with the words that name it."""

    meeting_bill_link_id: str
    bill_uid: str
    identifier: str
    bill_title: str | None = None
    state_code: str
    jurisdiction_name: str | None = None
    meeting_date: str
    match_method: str
    match_methods: list[str] = []
    match_text: str
    start_seconds: float | None = None
    url: str


class MeetingBills(BaseModel):
    available: bool = True
    total: int = 0
    bills: list[MeetingBill] = []


_COLS = """
    l.meeting_bill_link_id, l.video_id, l.event_meeting_id, l.meeting_date, l.jurisdiction_name, l.state_code,
    l.state, l.bill_uid, l.identifier, l.bill_title, l.match_method, l.match_methods, l.match_text,
    l.start_seconds, l.url
"""

BILL_MEETINGS_SQL = f"""
    SELECT {_COLS}, count(*) OVER ()::int AS total
    FROM meeting_bill_link l
    WHERE l.bill_uid = $1
    ORDER BY l.meeting_date DESC, l.meeting_bill_link_id
    LIMIT $2
"""

# One row per bill. A bill named both in the recording and in the agenda or minutes keeps the recording's row (it
# has the moment); ties break on the id so the pick is stable.
VIDEO_BILLS_SQL = f"""
    SELECT DISTINCT ON (l.bill_uid) {_COLS}
    FROM meeting_bill_link l
    WHERE l.video_id = $1
    ORDER BY l.bill_uid, l.meeting_bill_link_id
"""

MEETING_BILLS_SQL = f"""
    SELECT DISTINCT ON (l.bill_uid) {_COLS}
    FROM meeting_bill_link l
    WHERE l.event_meeting_id = $1
       OR l.video_id = (SELECT m.video_id FROM event_meeting m WHERE m.event_meeting_id = $1)
       OR l.event_meeting_document_id IN (
            SELECT d.event_meeting_document_id FROM event_meeting_document d WHERE d.event_meeting_id = $1)
    ORDER BY l.bill_uid, (l.video_id IS NULL), l.meeting_bill_link_id
"""


def _f(v: Any) -> float | None:
    return float(v) if v is not None else None


def _meeting(r: Any) -> BillMeeting:
    return BillMeeting(
        meeting_bill_link_id=r["meeting_bill_link_id"],
        video_id=r["video_id"],
        event_meeting_id=r["event_meeting_id"],
        meeting_date=r["meeting_date"].isoformat(),
        jurisdiction_name=r["jurisdiction_name"],
        state_code=r["state_code"],
        state=r["state"],
        match_method=r["match_method"],
        match_methods=list(r["match_methods"] or []),
        match_text=r["match_text"],
        start_seconds=_f(r["start_seconds"]),
        url=r["url"],
    )


def _bill(r: Any) -> MeetingBill:
    return MeetingBill(
        meeting_bill_link_id=r["meeting_bill_link_id"],
        bill_uid=r["bill_uid"],
        identifier=r["identifier"],
        bill_title=r["bill_title"],
        state_code=r["state_code"],
        jurisdiction_name=r["jurisdiction_name"],
        meeting_date=r["meeting_date"].isoformat(),
        match_method=r["match_method"],
        match_methods=list(r["match_methods"] or []),
        match_text=r["match_text"],
        start_seconds=_f(r["start_seconds"]),
        url=r["url"],
    )


def _bill_sort_key(b: MeetingBill) -> tuple:
    """HB 2 before HB 10: chamber letters, then the number as a number."""
    m = re.match(r"^\s*([A-Za-z. ]*?)\s*(\d+)", b.identifier)
    return (m.group(1).upper(), int(m.group(2))) if m else (b.identifier.upper(), 0)


async def _fetch(sql: str, *args: Any) -> list | None:
    """Rows, or None when meeting_bill_link isn't published on this database."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        try:
            return await conn.fetch(sql, *args)
        except asyncpg.exceptions.UndefinedTableError as e:
            logger.warning("meeting_bill_link not available: {}", e)
            return None


async def _bills_response(sql: str, key: Any) -> MeetingBills:
    try:
        rows = await _fetch(sql, key)
    except Exception as e:  # noqa: BLE001
        logger.error("meeting bills error for {}: {}", key, e)
        raise HTTPException(status_code=500, detail="Failed to load the bills this meeting named")
    if rows is None:
        return MeetingBills(available=False)
    bills = sorted((_bill(r) for r in rows), key=_bill_sort_key)
    return await redact_response(MeetingBills(total=len(bills), bills=bills), TEXT_FIELDS)


@router.get("/bills/{bill_uid}/meetings", response_model=BillMeetings)
async def bill_meetings(
    bill_uid: str = Path(..., description="bills.bill_uid (32 hex characters)"),
    limit: int = Query(50, ge=1, le=200),
) -> BillMeetings:
    """The meetings that named this bill, newest first, each with its quote and a link."""
    if not _BILL_UID.match(bill_uid):
        raise HTTPException(status_code=400, detail="bill_uid must be 32 hex characters")
    with tracer.start_as_current_span("bill-meetings") as span:
        span.set_attribute("bill.uid", bill_uid)
        try:
            rows = await _fetch(BILL_MEETINGS_SQL, bill_uid, limit)
        except Exception as e:  # noqa: BLE001
            span.record_exception(e)
            logger.error("bill meetings error for {}: {}", bill_uid, e)
            raise HTTPException(status_code=500, detail="Failed to load the meetings that named this bill")
        if rows is None:
            return BillMeetings(bill_uid=bill_uid, available=False)
        span.set_attribute("bill.meetings", len(rows))
        return await redact_response(
            BillMeetings(
                bill_uid=bill_uid,
                total=rows[0]["total"] if rows else 0,
                meetings=[_meeting(r) for r in rows],
            ),
            TEXT_FIELDS,
        )


@router.get("/meetings/{video_id}/bills", response_model=MeetingBills)
async def video_bills(video_id: str = Path(..., description="The meeting recording's video_id")) -> MeetingBills:
    """The state bills a meeting recording named, by identifier."""
    if not _VIDEO_ID.match(video_id):
        raise HTTPException(status_code=400, detail="Invalid video_id")
    with tracer.start_as_current_span("meeting-bills"):
        return await _bills_response(VIDEO_BILLS_SQL, video_id)


@router.get("/meeting/{event_meeting_id}/bills", response_model=MeetingBills)
async def meeting_bills(event_meeting_id: int = Path(..., ge=1)) -> MeetingBills:
    """The state bills an analyzed meeting named: in its recording, decisions, agenda or minutes."""
    with tracer.start_as_current_span("meeting-bills"):
        return await _bills_response(MEETING_BILLS_SQL, event_meeting_id)
