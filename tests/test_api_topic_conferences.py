"""GET /api/topics/{topic}/conferences (#2189): conferences tied to a topic, for a map and a list."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import topic_conferences as tc


class _Conn:
    def __init__(self, rows=None, topic=None, missing=False):
        self.rows = rows or []
        self.topic = topic if topic is not None else {"topic_id": 100018, "query_id": "homelessness-and-shelters"}
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows if sql is tc._CONFERENCES_SQL else []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.topic if sql is tc._TOPIC_SQL else None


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(tc, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tc.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _c(**kw) -> dict[str, Any]:
    base = {
        "conference_id": "c1", "conference_name": "RTFH Conference on Homelessness",
        "organizer_name": "Regional Task Force on Homelessness", "start_date": date(2026, 12, 9),
        "end_date": date(2026, 12, 10), "venue_name": "Hilton San Diego Bayfront", "city": "San Diego",
        "state_code": "CA", "state": "California", "scope": "state", "latitude": 32.7, "longitude": -117.2,
        "website_url": "https://www.rtfhsd.org/", "source_url": "https://cocalliance.org/conferences/",
        "source_name": "CoC Alliance", "scraped_at": datetime(2026, 12, 6, tzinfo=UTC),
    }
    base.update(kw)
    return base


def test_conferences_sourced_and_unmapped(monkeypatch) -> None:
    conn = _Conn(rows=[
        _c(),
        _c(conference_id="c2", conference_name="Annual Housing Colorado Conference", city=None, state_code="CO",
           state="CO", latitude=None, longitude=None, start_date=date(2027, 10, 13), end_date=date(2027, 10, 15)),
        _c(conference_id="c3", source_url=None),  # never listed: no source to credit
    ])
    r = _get(monkeypatch, conn, "/api/topics/homelessness-and-shelters/conferences")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2
    assert body["unmapped"] == ["Annual Housing Colorado Conference"]
    first = body["conferences"][0]
    assert first["start_date"] == "2026-12-09" and first["latitude"] == 32.7
    assert first["website_url"] == "https://www.rtfhsd.org/" and first["source_name"] == "CoC Alliance"
    assert body["conferences"][1]["state"] == "Colorado"
    assert body["source_url"] == "https://cocalliance.org/conferences/"
    assert body["last_updated"].startswith("2026-12-06")
    _, params = next(c for c in conn.calls if c[0] is tc._CONFERENCES_SQL)
    assert params == (100018, None, False)


def test_state_scope_keeps_national_and_past_flag(monkeypatch) -> None:
    conn = _Conn(rows=[_c()])
    body = _get(monkeypatch, conn, "/api/topics/100018/conferences", {"state": "ca", "include_past": "true"}).json()
    assert body["state_code"] == "CA" and body["state"] == "California"
    _, params = next(c for c in conn.calls if c[0] is tc._CONFERENCES_SQL)
    assert params == (100018, "CA", True)


def test_empty_unknown_and_unpublished(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(rows=[]), "/api/topics/data-centers/conferences").json()
    assert body["available"] is True and body["total"] == 0 and body["conferences"] == []
    conn = _Conn()
    conn.topic = None
    assert _get(monkeypatch, conn, "/api/topics/nope/conferences").status_code == 404
    r = _get(monkeypatch, _Conn(missing=True), "/api/topics/x/conferences")
    assert r.status_code == 200 and r.json()["available"] is False
