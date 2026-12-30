"""GET /api/meetings/{meeting_id}/calendar.ics (#2297): an upcoming meeting as one VEVENT, or 404."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import meeting_calendar as mc

UID = "c" * 32


def _upcoming(**kw: Any) -> dict:
    base = {
        "topic_upcoming_id": UID,
        "kind": "meeting",
        "item_date": date(2027, 1, 12),
        "item_time": "6:00 PM",
        "body_name": "City Council",
        "title": "Regular meeting",
        "location": "City Hall",
        "source_url": "https://example.gov/agenda/1",
        "state_code": "AL",
        "jurisdiction_name": "Tuscaloosa",
    }
    base.update(kw)
    return base


class _Conn:
    def __init__(self, row: dict | None = None, missing: bool = False):
        self.row, self.missing = row, missing
        self.calls: list[tuple[str, tuple]] = []

    async def fetchrow(self, sql: str, *args: Any):
        self.calls.append((sql, args))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("topic_upcoming")
        return self.row


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn, path: str) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(mc, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(mc.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(path)

    return asyncio.run(go())


def test_upcoming_meeting_is_one_timed_vevent(monkeypatch) -> None:
    conn = _Conn(_upcoming())
    r = _get(monkeypatch, conn, f"/api/meetings/{UID}/calendar.ics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/calendar")
    body = r.text.replace("\r\n ", "")
    assert body.count("BEGIN:VEVENT") == 1
    assert "DTSTART;TZID=America/Chicago:20270112T180000" in body
    assert "SUMMARY:City Council: Regular meeting (Tuscaloosa)" in body
    assert "LOCATION:City Hall" in body
    assert f"UID:meeting-{UID}@open-navigator" in body
    sql, args = conn.calls[0]
    assert sql is mc.UPCOMING_SQL and args == (UID, ["meeting", "hearing", "event"])
    assert "item_date >= current_date" in sql


def test_unreadable_time_and_split_state_is_all_day(monkeypatch) -> None:
    body = _get(
        monkeypatch,
        _Conn(_upcoming(item_time="TBD", state_code="TX", location=None)),
        f"/api/meetings/{UID}/calendar.ics",
    ).text
    assert "DTSTART;VALUE=DATE:20270112" in body and "LOCATION" not in body


def test_event_meeting_id_reads_event_meeting_as_all_day(monkeypatch) -> None:
    row = {
        "event_meeting_id": 4008,
        "body_name": "Planning Commission",
        "jurisdiction_name": "Mobile",
        "state_code": "AL",
        "meeting_date": "2027-02-01",
    }
    conn = _Conn(row)
    r = _get(monkeypatch, conn, "/api/meetings/4008/calendar.ics")
    assert r.status_code == 200
    assert (
        "DTSTART;VALUE=DATE:20270201" in r.text
        and "UID:meeting-4008@open-navigator" in r.text
    )
    assert conn.calls[0][0] is mc.EVENT_MEETING_SQL and conn.calls[0][1] == (4008,)


def test_unknown_past_or_unpublished_is_404(monkeypatch) -> None:
    assert (
        _get(monkeypatch, _Conn(None), f"/api/meetings/{UID}/calendar.ics").status_code
        == 404
    )
    assert (
        _get(
            monkeypatch, _Conn(missing=True), f"/api/meetings/{UID}/calendar.ics"
        ).status_code
        == 404
    )


def test_zone_named_in_the_notice_wins(monkeypatch) -> None:
    body = _get(
        monkeypatch,
        _Conn(_upcoming(item_time="6:00 PM ET")),
        f"/api/meetings/{UID}/calendar.ics",
    ).text
    assert "DTSTART;TZID=America/New_York:20270112T180000" in body


def test_past_or_malformed_event_meeting_date_is_404(monkeypatch) -> None:
    for d in ("2020-01-01", "2026-13-45", "", None):
        row = {
            "event_meeting_id": 7,
            "body_name": "Council",
            "jurisdiction_name": "Mobile",
            "state_code": "AL",
            "meeting_date": d,
        }
        assert (
            _get(monkeypatch, _Conn(row), "/api/meetings/7/calendar.ics").status_code
            == 404
        )


def test_bad_id_is_400(monkeypatch) -> None:
    assert (
        _get(monkeypatch, _Conn(), "/api/meetings/not-an-id/calendar.ics").status_code
        == 400
    )
    assert _get(monkeypatch, _Conn(), "/api/meetings/0/calendar.ics").status_code == 400
    assert (
        _get(monkeypatch, _Conn(), "/api/meetings/99999999999/calendar.ics").status_code
        == 400
    )


def test_a_place_list_meeting_is_found_in_upcoming_meeting(monkeypatch) -> None:
    """#4571: a 32-hex id topic_upcoming doesn't hold is looked up in upcoming_meeting."""

    class _Two(_Conn):
        async def fetchrow(self, sql: str, *args: Any):
            self.calls.append((sql, args))
            return self.row if sql is mc.UPCOMING_MEETING_SQL else None

    conn = _Two(_upcoming(item_time=None, location=None))
    r = _get(monkeypatch, conn, f"/api/meetings/{UID}/calendar.ics")
    assert r.status_code == 200 and "DTSTART;VALUE=DATE:20270112" in r.text
    assert [c[0] for c in conn.calls] == [mc.UPCOMING_SQL, mc.UPCOMING_MEETING_SQL]
    assert (
        conn.calls[1][1] == (UID,)
        and "meeting_date >= current_date" in conn.calls[1][0]
    )


def test_upcoming_meeting_not_published_is_404_not_500(monkeypatch) -> None:
    class _Old(_Conn):
        async def fetchrow(self, sql: str, *args: Any):
            self.calls.append((sql, args))
            if sql is mc.UPCOMING_MEETING_SQL:
                raise asyncpg.exceptions.UndefinedTableError("upcoming_meeting")

    assert (
        _get(monkeypatch, _Old(), f"/api/meetings/{UID}/calendar.ics").status_code
        == 404
    )


@pytest.mark.parametrize("field", ["title", "body_name"])
def test_an_unsafe_title_or_board_is_404_never_an_entry(monkeypatch, field: str) -> None:
    r = _get(monkeypatch, _Conn(_upcoming(**{field: "XXX adult videos"})), f"/api/meetings/{UID}/calendar.ics")
    assert r.status_code == 404 and "XXX" not in r.text
