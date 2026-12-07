"""GET /api/public-services (#2357): how to use 311 or boat registration where a person lives."""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import public_services as ps


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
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


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ps, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ps.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/public-services", params=params)

    return asyncio.run(go())


ROW = {
    "jurisdiction_id": "tuscaloosa_0177256",
    "service": "311",
    "service_name": "Tuscaloosa 311",
    "scope": "local",
    "portal_url": "https://www.tuscaloosa.com/tuscaloosa311",
    "steps": ["Dial 311 within City limits, or call 205-248-5311."],
    "documents": None,
    "fees_text": None,
    "phone": "311 or 205-248-5311",
    "source_url": "https://www.tuscaloosa.com/tuscaloosa311",
    "checked_date": dt.date(2026, 12, 7),
    "stale": False,
    "notes": None,
    "state_code": "AL",
    "state": "Alabama",
}


def test_returns_rows_with_source_and_date(monkeypatch):
    conn = _Conn([ROW])
    r = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256", "service": "311"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    item = body["items"][0]
    assert item["source_url"] and item["checked_date"] == "2026-12-07" and item["documents"] == []
    assert conn.calls[0][1][:2] == ("tuscaloosa_0177256", "311")


def test_no_row_is_empty_with_a_note_not_invented(monkeypatch):
    r = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "x_0100000"})
    body = r.json()
    assert body["available"] is True and body["items"] == [] and "No checked source" in body["note"]


def test_unpublished_relation_is_not_available(monkeypatch):
    body = _get(monkeypatch, _Conn(missing=True), {"jurisdiction_id": "x_0100000"}).json()
    assert body["available"] is False and body["items"] == []


def test_bad_service_and_id_are_422(monkeypatch):
    assert _get(monkeypatch, _Conn(), {"jurisdiction_id": "x", "service": "parking"}).status_code == 422
    assert _get(monkeypatch, _Conn(), {"jurisdiction_id": "x y;"}).status_code == 422
