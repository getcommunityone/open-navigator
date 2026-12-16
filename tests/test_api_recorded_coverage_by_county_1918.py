"""#1918: GET /api/coverage/recorded-meetings/by-county, recorded coverage per county for the county map."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import recorded_coverage as cov


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None):
        self.rows, self.error = rows or [], error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, params: dict[str, Any] | None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cov, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cov.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/coverage/recorded-meetings/by-county", params=params)

    return asyncio.run(go())


def test_counties_for_a_state(monkeypatch):
    # Test fixture only: the route's row shape.
    rows = [
        {"county_geoid": "51013", "county": "Arlington County", "governments": 2, "meetings": 40},
        {"county_geoid": "51059", "county": "Fairfax County", "governments": 3, "meetings": 12},
    ]
    conn = _Conn(rows=rows)
    r = _get(monkeypatch, conn, {"state": "va"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["state_code"] == "VA"
    assert [c["county_geoid"] for c in body["counties"]] == ["51013", "51059"]
    assert body["counties"][0] == {"county_geoid": "51013", "county": "Arlington County", "governments": 2, "meetings": 40}
    sql, params = conn.calls[0]
    assert "FROM recorded_meeting_county" in sql and params == ("VA",)


def test_a_state_with_no_recorded_county_is_available_and_empty(monkeypatch):
    body = _get(monkeypatch, _Conn(rows=[]), {"state": "WY"}).json()
    assert body == {"state_code": "WY", "available": True, "counties": []}


def test_missing_table_is_unavailable_not_none(monkeypatch):
    conn = _Conn(error=asyncpg.exceptions.UndefinedTableError("recorded_meeting_county"))
    body = _get(monkeypatch, conn, {"state": "AL"}).json()
    assert body == {"state_code": "AL", "available": False, "counties": []}


def test_state_is_required_and_must_be_two_letters(monkeypatch):
    assert _get(monkeypatch, _Conn(), None).status_code == 422
    assert _get(monkeypatch, _Conn(), {"state": "Virginia"}).status_code == 400
    assert _get(monkeypatch, _Conn(), {"state": "1A"}).status_code == 400
