"""#2602: ``GET /api/meeting/by-video/{video_id}`` returns the light AI headline for a recording with no meeting page.

The DB layer is mocked: a fake connection answers the three lookups (main copy, meeting page, headline).
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import meetings

VID = "abcdefghijk"


RECENT = {"recent_transcribed_meeting": {"state_code": "AL", "jurisdiction_name": "Tuscaloosa City Schools"}}


class _Row(dict):
    """asyncpg.Record stand-in."""


class _Conn:
    def __init__(self, emid: int | None, headline: dict[str, Any] | None, recording: dict[str, dict[str, Any]] | None = None):
        self.emid = emid
        self.headline = headline
        self.recording = RECENT if recording is None else recording
        self.calls: list[str] = []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append(sql)
        if "meeting_source_map" in sql:
            return None
        return self.emid

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append(sql)
        assert params == (VID,)
        for table in ("recent_transcribed_meeting", "place_transcribed_meeting"):
            if table in sql:
                return _Row(self.recording[table]) if table in self.recording else None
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
    assert _get(monkeypatch, _Conn(None, empty, {})).status_code == 404
    assert _get(monkeypatch, _Conn(None, None, {})).status_code == 404


def _held(**kw) -> dict[str, Any]:
    return {"meeting_title": "Example City Council", "meeting_date": "2026-12-08", "jurisdiction_id": "example_01",
            "jurisdiction_name": "Example City", "city": None, "state_code": "AL", **kw}


@pytest.mark.parametrize("table", ["recent_transcribed_meeting", "place_transcribed_meeting"])
def test_a_recording_nobody_has_read_still_gives_its_own_title_day_and_town(monkeypatch, table: str) -> None:
    """#5569: 51,659 recordings opened a page called only "Meeting recording", with no town and no day."""
    async def fetch(self, sql: str, *params: Any):
        return [{"jurisdiction_id": "example_01", "name": "Example City", "display_name": "Example City", "state_code": "AL"}]

    monkeypatch.setattr(_Conn, "fetch", fetch, raising=False)
    body = _get(monkeypatch, _Conn(None, None, {table: _held()})).json()
    assert body == {
        "video_id": VID, "event_meeting_id": None, "title": "Example City Council", "meeting_date": "2026-12-08",
        "jurisdiction_name": "Example City", "state_code": "AL", "jurisdiction_id": "example_01",
        "jurisdiction_place_name": "Example City",
    }
    # A town of the same name in another state is not this one: no page to open, nothing to follow.
    other = _get(monkeypatch, _Conn(None, None, {table: _held(state_code="GA")})).json()
    assert other["jurisdiction_name"] == "Example City" and other["jurisdiction_id"] is None


def test_the_recordings_title_goes_through_the_privacy_filter(monkeypatch) -> None:
    held = {"recent_transcribed_meeting": _held(meeting_title="Hearing for 4127 Elmwood Street")}
    assert "4127" not in _get(monkeypatch, _Conn(None, None, held)).json()["title"]


def test_the_headline_text_is_redacted_like_every_served_headline(monkeypatch) -> None:
    private = "Johnathan Pemberton of 4127 Elmwood Street asked for a variance."
    body = _get(monkeypatch, _Conn(None, _headline(headline_summary=private))).json()
    assert "4127 Elmwood" not in body["headline_summary"]
    decided = '[{"headline": "Johnathan Pemberton of 4127 Elmwood Street got a variance", "outcome": "approved"}]'
    body = _get(monkeypatch, _Conn(None, _headline(headline_decisions=decided))).json()
    assert "4127 Elmwood" not in body["headline_decisions"][0]["headline"]


def test_the_headline_is_redacted_with_its_place(monkeypatch) -> None:
    seen: list[tuple[Any, Any]] = []
    real = meetings.redact_response

    async def spy(payload, *a, **kw):
        seen.append((kw.get("state_code"), kw.get("jurisdiction")))
        return await real(payload, *a, **kw)

    monkeypatch.setattr(meetings, "redact_response", spy)
    assert _get(monkeypatch, _Conn(None, _headline())).status_code == 200
    assert seen == [("AL", "Tuscaloosa City Schools")]
