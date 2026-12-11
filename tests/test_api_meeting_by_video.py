"""#3069: GET /api/meeting/by-video/{video_id} resolves a recording to our meeting page (DB mocked)."""

from __future__ import annotations

import asyncio

import httpx
from fastapi import FastAPI

from api.routes import meetings


class _Conn:
    def __init__(self, answers):
        self.answers = answers  # substring of the SQL -> value
        self.sql: list[str] = []

    async def fetchval(self, sql, *params):
        self.sql.append(sql)
        for key, val in self.answers.items():
            if key in sql:
                return val
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _A:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *_):
                return None

        return _A()


def _get(monkeypatch, conn, path):
    async def _pool():
        return _Pool(conn)

    monkeypatch.setattr(meetings, "get_db_pool", _pool)
    app = FastAPI()
    app.include_router(meetings.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path)

    return asyncio.run(go())


def test_youtube_video_with_an_analyzed_meeting(monkeypatch):
    conn = _Conn({"FROM event_meeting": 79880})
    r = _get(monkeypatch, conn, "/api/meeting/by-video/MCFrozzS4e0")
    assert r.status_code == 200
    assert r.json() == {"event_meeting_id": 79880, "openpublica_meeting_id": None}


def test_video_we_hold_no_meeting_for_is_all_null(monkeypatch):
    r = _get(monkeypatch, _Conn({}), "/api/meeting/by-video/MCFrozzS4e0")
    assert r.json() == {"event_meeting_id": None, "openpublica_meeting_id": None}


def test_openpublica_recording_url_resolves_to_its_meeting(monkeypatch):
    conn = _Conn({"video_url = $1": "6b1485fd4493dfbf9a328752"})
    r = _get(monkeypatch, conn, "/api/meeting/by-video/recording?url=https://archive.org/download/openpublica-x/x.mp4")
    assert r.json() == {"event_meeting_id": None, "openpublica_meeting_id": "6b1485fd4493dfbf9a328752"}


def test_openpublica_video_id_needs_no_lookup(monkeypatch):
    r = _get(monkeypatch, _Conn({}), "/api/meeting/by-video/openpublica:abc123")
    assert r.json()["openpublica_meeting_id"] == "abc123"
