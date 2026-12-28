"""GET /api/places/tract/{tract} (#5463). No network, no warehouse; every row is made up."""

from __future__ import annotations

import datetime as dt
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import places_tract as pt


def client(monkeypatch, rows) -> TestClient:
    class Conn:
        async def fetch(self, sql, *args):
            return rows if "t.place_type" in sql else []

    class Pool:
        @asynccontextmanager
        async def acquire(self):
            yield Conn()

    async def pool():
        return Pool()

    async def no_officials():
        return None

    monkeypatch.setattr(pt, "get_db_pool", pool)
    monkeypatch.setattr(pt, "ensure_officials", no_officials)
    app = FastAPI()
    app.include_router(pt.router, prefix="/api")
    return TestClient(app)


def row(**over):
    return {"meeting_key": "abc", "place_name": "Elm Park", "place_type": "park", "is_private_home": False,
            "quote": "Fix Elm Park.", "start_seconds": 30, "state_code": "ZZ", "jurisdiction_name": "Testville",
            "meeting_date": dt.date(2026, 1, 2), "meeting_title": "Council",
            "video_url": "https://www.youtube.com/watch?v=abc", **over}  # fmt: skip


def test_a_clip_starts_at_the_quote_and_a_home_is_never_named(monkeypatch) -> None:
    rows = [row(), row(place_name=None, place_type="home", is_private_home=True, start_seconds=None, quote=None)]
    got = client(monkeypatch, rows).get("/api/places/tract/01125010100").json()
    assert got["clips"][0]["url"] == "https://www.youtube.com/watch?v=abc&t=30s"
    assert (got["clips"][1]["place"], got["clips"][1]["url"]) == (pt.PRIVATE_HOME, "https://www.youtube.com/watch?v=abc")


def test_only_an_eleven_digit_tract_is_asked_about(monkeypatch) -> None:
    assert client(monkeypatch, []).get("/api/places/tract/011250101001").status_code == 422


def test_unsafe_words_are_left_out_and_newest_is_first() -> None:
    assert "!~*" in pt.CLIPS_SQL and "!~*" in pt.DECISIONS_SQL
    assert "ORDER BY t.meeting_date DESC" in pt.CLIPS_SQL and "ORDER BY meeting_date DESC" in pt.DECISIONS_SQL
