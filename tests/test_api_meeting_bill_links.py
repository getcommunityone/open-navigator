"""Meetings <-> the state bills they name (#1072): /api/bills/{uid}/meetings, /api/meetings/{video}/bills,
/api/meeting/{id}/bills, and the bill page reading a bill by its bill_uid."""
from __future__ import annotations

import asyncio
import os
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import meeting_bill_links as mbl

UID = "e20417e8fa2656bc55d99b5f4d58c8a9"


def _row(**kw: Any) -> dict:
    base = {
        "meeting_bill_link_id": "a" * 32,
        "video_id": "sVOzLfXq0ro",
        "event_meeting_id": None,
        "meeting_date": date(2026, 3, 3),
        "jurisdiction_name": "Mobile",
        "state_code": "AL",
        "state": "Alabama",
        "bill_uid": UID,
        "identifier": "HB 162",
        "bill_title": "A bill",
        "match_method": "transcript",
        "match_methods": ["transcript"],
        "match_text": "the council supports <mark>HB 162</mark> this session",
        "start_seconds": 1166.4,
        "url": "https://www.youtube.com/watch?v=sVOzLfXq0ro&t=1166s",
        "total": 1,
    }
    base.update(kw)
    return base


class _Conn:
    def __init__(self, rows: list[dict] | None = None, missing: bool = False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *args: Any):
        self.calls.append((sql, args))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("meeting_bill_link")
        return self.rows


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

    async def no_officials():
        return None

    monkeypatch.setattr(mbl, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(mbl.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path)

    return asyncio.run(go())


def test_bill_meetings_newest_first_with_quote(monkeypatch) -> None:
    conn = _Conn([_row(total=2), _row(meeting_bill_link_id="b" * 32, meeting_date=date(2025, 1, 2), total=2)])
    r = _get(monkeypatch, conn, f"/api/bills/{UID}/meetings")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2
    assert [m["meeting_date"] for m in body["meetings"]] == ["2026-03-03", "2025-01-02"]
    assert "<mark>HB 162</mark>" in body["meetings"][0]["match_text"]
    assert body["meetings"][0]["start_seconds"] == 1166.4
    sql, args = conn.calls[0]
    assert sql is mbl.BILL_MEETINGS_SQL and args == (UID, 50)
    assert "ORDER BY l.meeting_date DESC" in sql


def test_bill_meetings_rejects_a_non_uid(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(), "/api/bills/al-HB 162/meetings")
    assert r.status_code == 400


def test_bill_meetings_empty_is_zero_not_a_guess(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([]), f"/api/bills/{UID}/meetings").json()
    assert body == {"bill_uid": UID, "available": True, "total": 0, "meetings": []}


def test_missing_mart_says_unavailable(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(missing=True), f"/api/bills/{UID}/meetings").json()
    assert body["available"] is False and body["meetings"] == []
    body = _get(monkeypatch, _Conn(missing=True), "/api/meetings/sVOzLfXq0ro/bills").json()
    assert body["available"] is False and body["bills"] == []


def test_video_bills_sorted_by_chamber_then_number(monkeypatch) -> None:
    rows = [
        _row(bill_uid="1" * 32, identifier="SB 3"),
        _row(bill_uid="2" * 32, identifier="HB 10"),
        _row(bill_uid="3" * 32, identifier="HB 2"),
    ]
    conn = _Conn(rows)
    body = _get(monkeypatch, conn, "/api/meetings/sVOzLfXq0ro/bills").json()
    assert [b["identifier"] for b in body["bills"]] == ["HB 2", "HB 10", "SB 3"]
    assert body["total"] == 3
    assert conn.calls[0][0] is mbl.VIDEO_BILLS_SQL and conn.calls[0][1] == ("sVOzLfXq0ro",)


def test_meeting_bills_reads_the_meeting_and_its_documents(monkeypatch) -> None:
    conn = _Conn([_row()])
    body = _get(monkeypatch, conn, "/api/meeting/4008/bills").json()
    assert body["bills"][0]["bill_uid"] == UID
    sql, args = conn.calls[0]
    assert sql is mbl.MEETING_BILLS_SQL and args == (4008,)
    assert "event_meeting_document" in sql


def test_video_bills_rejects_odd_ids(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), "/api/meetings/bad%20id!/bills").status_code == 400


# --- live: against the local warehouse when it is reachable ---------------------------------------------------------

_DSN = os.getenv("NEON_DATABASE_URL_DEV") or os.getenv("DATABASE_URL")


def _live(sql: str, *args: Any) -> list:
    async def go():
        conn = await asyncpg.connect(_DSN, server_settings={"search_path": "public"})
        try:
            return await conn.fetch(sql, *args)
        finally:
            await conn.close()

    return asyncio.run(go())


@pytest.fixture(scope="module")
def live_link() -> dict:
    if not _DSN:
        pytest.skip("no warehouse DSN")
    try:
        rows = _live("SELECT * FROM meeting_bill_link WHERE event_meeting_id IS NOT NULL ORDER BY meeting_date DESC LIMIT 1")
    except (OSError, asyncpg.PostgresError) as e:
        pytest.skip(f"warehouse not reachable: {e}")
    if not rows:
        pytest.skip("meeting_bill_link is empty")
    return dict(rows[0])


def test_live_bill_meetings_match_the_mart(live_link) -> None:
    rows = _live(mbl.BILL_MEETINGS_SQL, live_link["bill_uid"], 200)
    (n,) = _live("SELECT count(*) FROM meeting_bill_link WHERE bill_uid = $1", live_link["bill_uid"])[0]
    assert rows and rows[0]["total"] == n
    assert all("<mark>" in r["match_text"] for r in rows)
    dates = [r["meeting_date"] for r in rows]
    assert dates == sorted(dates, reverse=True)


def test_live_meeting_bills_include_its_recording(live_link) -> None:
    by_meeting = {r["bill_uid"] for r in _live(mbl.MEETING_BILLS_SQL, live_link["event_meeting_id"])}
    assert live_link["bill_uid"] in by_meeting
    if live_link["video_id"]:
        by_video = _live(mbl.VIDEO_BILLS_SQL, live_link["video_id"])
        assert {r["bill_uid"] for r in by_video} <= by_meeting
        assert len(by_video) == len({r["bill_uid"] for r in by_video})
