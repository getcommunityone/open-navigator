"""GET /api/business-help/points (#2837): SBA business help offices for the Jobs and workforce map."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import business_help as bh


class _Conn:
    def __init__(self, rows=None, missing=False, broken=False):
        self.rows = rows or []
        self.missing = missing
        self.broken = broken
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("connection reset")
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


def _get(monkeypatch, conn: _Conn, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(bh, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(bh.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/business-help/points", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    # A test fixture, not real data: the office, address and URLs are made up.
    base = {
        "office_id": "sbdc:1", "kind": "sbdc", "name": "Example SBDC", "address": "1 Main St, Tuscaloosa, AL 35401",
        "state_code": "AL", "latitude": 33.2, "longitude": -87.5, "website_url": "https://sbdc.example",
        "source_url": "https://source.example/sbdc/1", "fetched_at": datetime(2026, 12, 1, 12, 0, tzinfo=UTC),
    }
    base.update(kw)
    return base


def test_points_are_lean_counted_by_kind_and_sourced(monkeypatch) -> None:
    rows = [
        _row(),
        _row(office_id="score:7", kind="score", name=None, website_url=None,
             fetched_at=datetime(2026, 12, 3, 9, 30, tzinfo=UTC)),
    ]
    r = _get(monkeypatch, _Conn(rows=rows))
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2
    assert body["state_code"] is None and body["kind"] is None
    assert body["by_kind"] == {"sbdc": 1, "score": 1}
    assert body["points"][0] == {
        "office_id": "sbdc:1", "kind": "sbdc", "name": "Example SBDC", "address": "1 Main St, Tuscaloosa, AL 35401",
        "state_code": "AL", "latitude": 33.2, "longitude": -87.5, "website_url": "https://sbdc.example",
        "source_url": "https://source.example/sbdc/1",
    }
    assert body["points"][1]["name"] == "SCORE chapter"  # a nameless office is called by its kind, never invented
    src = body["source"]
    assert src["name"].startswith("U.S. Small Business Administration") and src["url"].startswith("https://www.sba.gov/")
    assert src["fetched_at"].startswith("2026-12-03T09:30")


def test_only_placed_offices_of_known_kinds_and_no_people_are_selected(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn).json()
    sql, _ = conn.calls[0]
    assert "latitude IS NOT NULL" in sql and "longitude IS NOT NULL" in sql
    assert "kind IN ('sbdc', 'score', 'wbc')" in sql
    for personal in ("email", "counselor", "contact_name", "phone"):
        assert personal not in sql.lower()
    assert set(body["points"][0]) == {
        "office_id", "kind", "name", "address", "state_code", "latitude", "longitude", "website_url", "source_url",
    }


def test_state_and_kind_filters_reach_the_query(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn, {"state": "al", "kind": "sbdc"}).json()
    assert body["state_code"] == "AL" and body["kind"] == "sbdc"
    assert conn.calls[0][1] == ("AL", "sbdc")
    assert _get(monkeypatch, _Conn(), {"kind": "bank"}).status_code == 422


def test_unpublished_table_is_an_explicit_empty_state(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True), {"state": "AL"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is False and body["points"] == [] and body["total"] == 0 and body["by_kind"] == {}
    assert body["state_code"] == "AL" and body["source"]["fetched_at"] is None


def test_an_empty_published_table_is_available_with_no_points(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(rows=[])).json()
    assert body["available"] is True and body["total"] == 0 and body["source"]["fetched_at"] is None


def test_a_database_failure_is_a_503_not_an_empty_map(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(broken=True))
    assert r.status_code == 503
