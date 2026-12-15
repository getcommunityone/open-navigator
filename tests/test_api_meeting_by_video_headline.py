"""#2602: ``GET /api/meeting/by-video/{video_id}`` returns the light AI headline for a recording with no meeting page.

The DB layer is mocked: a fake connection answers the three lookups (main copy, meeting page, headline).
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import meetings

VID = "abcdefghijk"


class _Row(dict):
    """asyncpg.Record stand-in."""


class _Conn:
    def __init__(self, emid: int | None, headline: dict[str, Any] | None):
        self.emid = emid
        self.headline = headline
        self.calls: list[str] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append(sql)
        if "meeting_source_map" in sql:
            return None
        return self.emid

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append(sql)
        assert params == (VID,)
        if "recent_transcribed_meeting" in sql:
            return _Row(state_code="AL", jurisdiction_name="Tuscaloosa City Schools")
        return _Row(self.headline) if self.headline is not None else None


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _A:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *_):
                return None

        return _A()


def _get(monkeypatch, conn: _Conn, video_id: str = VID) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    async def no_officials():
        return None

    monkeypatch.setattr(meetings, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(meetings.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/meeting/by-video/{video_id}")

    return asyncio.run(go())


def _headline(**kw) -> dict[str, Any]:
    return {
        "headline_title": "Council weighs the rezoning",
        "headline_summary": "The council heard the rezoning request and set a vote for next month.",
        "headline_decisions": '[{"headline": "Set the vote date", "outcome": "approved"}]',
        **kw,
    }


def test_a_recording_with_a_headline_but_no_page_returns_the_headline(monkeypatch) -> None:
    res = _get(monkeypatch, _Conn(None, _headline()))
    assert res.status_code == 200
    body = res.json()
    assert body["video_id"] == VID and body["event_meeting_id"] is None
    assert body["headline_title"] == "Council weighs the rezoning"
    assert body["headline_source"] == "ai_headline"
    assert body["headline_decisions"] == [{"headline": "Set the vote date", "outcome": "approved"}]


def test_a_meeting_page_wins_and_no_headline_is_looked_up(monkeypatch) -> None:
    conn = _Conn(4021, _headline())
    body = _get(monkeypatch, conn).json()
    assert body["event_meeting_id"] == 4021 and body.get("headline_summary") is None
    assert not any("meeting_headline" in sql for sql in conn.calls)


def test_no_page_and_no_headline_is_still_404(monkeypatch) -> None:
    empty = {"headline_title": None, "headline_summary": None, "headline_decisions": None}
    assert _get(monkeypatch, _Conn(None, empty)).status_code == 404
    assert _get(monkeypatch, _Conn(None, None)).status_code == 404


def test_the_headline_text_is_redacted_like_every_served_headline(monkeypatch) -> None:
    private = "Johnathan Pemberton of 4127 Elmwood Street asked for a variance."
    body = _get(monkeypatch, _Conn(None, _headline(headline_summary=private))).json()
    assert "4127 Elmwood" not in body["headline_summary"]


def test_the_headline_is_redacted_with_its_place(monkeypatch) -> None:
    seen: list[tuple[Any, Any]] = []
    real = meetings.redact_response

    async def spy(payload, *a, **kw):
        seen.append((kw.get("state_code"), kw.get("jurisdiction")))
        return await real(payload, *a, **kw)

    monkeypatch.setattr(meetings, "redact_response", spy)
    assert _get(monkeypatch, _Conn(None, _headline())).status_code == 200
    assert seen == [("AL", "Tuscaloosa City Schools")]
