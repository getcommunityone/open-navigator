"""GET /api/funding/grants (#2835): open workforce grants a nonprofit can apply for."""
from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import funding_grants as fg


class _Conn:
    def __init__(self, rows=None, missing=False, as_of=None):
        self.rows = rows or []
        self.missing = missing
        self.as_of = as_of
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows

    async def fetchrow(self, sql: str, *params: Any):
        return {"as_of": self.as_of}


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

    monkeypatch.setattr(fg, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(fg.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/funding/grants", params=params)

    return asyncio.run(go())


OK = {"audience": "nonprofit", "topic": "jobs-and-workforce"}
FETCHED = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


def _row(**kw) -> dict[str, Any]:
    base = {
        "opportunity_id": "351234", "title": "Reentry Employment Opportunities", "agency_name": "Employment and Training Administration",
        "close_date": date(2027, 1, 15), "external_url": "https://www.grants.gov/search-results-detail/351234",
        "match_reason": "agency", "as_of": FETCHED,
    }
    base.update(kw)
    return base


def test_returns_items_and_as_of(monkeypatch):
    conn = _Conn([_row(), _row(opportunity_id="2", close_date=None, match_reason="keyword")])
    r = _get(monkeypatch, conn, OK)
    assert r.status_code == 200
    body = r.json()
    assert body["as_of"] == FETCHED.isoformat()
    assert [i["opportunity_id"] for i in body["items"]] == ["351234", "2"]
    assert body["items"][0]["close_date"] == "2027-01-15"
    assert body["items"][1]["close_date"] is None
    assert body["items"][1]["match_reason"] == "keyword"
    assert set(body["items"][0]) == {"opportunity_id", "title", "agency_name", "close_date", "external_url", "match_reason"}


def test_sql_encodes_the_match_rule(monkeypatch):
    conn = _Conn([_row()])
    _get(monkeypatch, conn, OK)
    sql, params = conn.calls[0]
    for needle in ("g.is_open", "ARRAY['12','13','99']", "ARRAY['ELT','BC']", "LIKE 'DOL%'", "LIKE '17.%'",
                   "grants_workforce_keyword", "ORDER BY close_date ASC NULLS LAST"):
        assert needle in sql
    assert params == (50,)
    # public schema only: no schema-qualified gold/bronze reads
    assert "gold." not in sql and "bronze." not in sql


def test_empty_keeps_as_of_from_table(monkeypatch):
    r = _get(monkeypatch, _Conn([], as_of=FETCHED), OK)
    assert r.json() == {"as_of": FETCHED.isoformat(), "items": []}


def test_empty_table_has_no_as_of(monkeypatch):
    assert _get(monkeypatch, _Conn([]), OK).json() == {"as_of": None, "items": []}


def test_only_the_two_values_are_accepted(monkeypatch):
    conn = _Conn([_row()])
    assert _get(monkeypatch, conn, {"audience": "city", "topic": "jobs-and-workforce"}).status_code == 422
    assert _get(monkeypatch, conn, {"audience": "nonprofit", "topic": "housing"}).status_code == 422
    assert _get(monkeypatch, conn, {"audience": "nonprofit"}).status_code == 422
    assert conn.calls == []


def test_missing_relation_is_an_empty_answer(monkeypatch):
    r = _get(monkeypatch, _Conn(missing=True), OK)
    assert r.status_code == 200 and r.json() == {"as_of": None, "items": []}
