"""GET /api/decision-stance (#854): public comment per decision by stance, sorted by net support.

No warehouse: a fake pool. Rows are test-only stand-ins.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import decision_stance as ds


class _Conn:
    def __init__(self, rows=None, total=0, missing=False):
        self.rows = rows or []
        self.total = total
        self.missing = missing
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("decision_public_stance")
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.total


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


def _get(monkeypatch, conn: _Conn, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ds, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ds.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/decision-stance", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict:
    base = {
        "event_decision_id": "101", "headline": "Approve the rezoning", "decision_statement": None, "jurisdiction_name": "Testville",
        "state_code": "ZZ", "state": "Testland", "meeting_date": "2026-03-03",
        "speakers_for": 5, "speakers_against": 2, "speakers_question": 1, "speakers_neutral": 0, "speakers_total": 8,
    }
    base.update(kw)
    return base


def test_lists_counts_and_net_support(monkeypatch) -> None:
    conn = _Conn(rows=[_row()], total=1)
    r = _get(monkeypatch, conn, {"state": "zz", "city": "Testville"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 1 and body["order"] == "net_support"
    assert body["state_code"] == "ZZ" and body["city"] == "Testville"
    item = body["items"][0]
    assert item["net_support"] == 3 and item["speakers_total"] == 8 and item["meeting_date"] == "2026-03-03"
    list_sql, list_params = conn.calls[0]
    count_sql, count_params = conn.calls[1]
    assert "ORDER BY (s.speakers_for - s.speakers_against) DESC" in list_sql
    assert list_params == ("ZZ", "Testville", 25, 0) and count_params == ("ZZ", "Testville")
    assert "lower(d.jurisdiction_name) = lower($2)" in count_sql


def test_city_without_state_is_dropped(monkeypatch) -> None:
    conn = _Conn(rows=[], total=0)
    body = _get(monkeypatch, conn, {"city": "Testville"}).json()
    assert body["city"] is None and conn.calls[1][1] == ()


def test_order_by_total(monkeypatch) -> None:
    conn = _Conn(rows=[], total=0)
    _get(monkeypatch, conn, {"order": "total"})
    assert "ORDER BY s.speakers_total DESC" in conn.calls[0][0]


def test_unpublished_mart_is_unavailable_not_zero(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(missing=True)).json()
    assert body == {"available": False, "state_code": None, "city": None, "order": "net_support", "total": 0, "items": []}


def test_limit_is_capped(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"limit": 101}).status_code == 422


def _get_one(monkeypatch, conn: _Conn, decision_id: str) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ds, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ds.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/decision-stance/{decision_id}")

    return asyncio.run(go())


def test_one_decision_returns_its_counts(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    r = _get_one(monkeypatch, conn, "101")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["item"]["speakers_total"] == 8
    assert body["item"]["net_support"] == 3
    sql, params = conn.calls[0]
    assert "s.event_decision_id = $1" in sql and "LIMIT 1" in sql
    assert params == ("101",)


def test_one_decision_without_comment_is_null_not_zero(monkeypatch) -> None:
    r = _get_one(monkeypatch, _Conn(rows=[]), "202")
    assert r.status_code == 200
    assert r.json() == {"available": True, "item": None}


def test_one_decision_unpublished_mart(monkeypatch) -> None:
    r = _get_one(monkeypatch, _Conn(missing=True), "202")
    assert r.json() == {"available": False, "item": None}
