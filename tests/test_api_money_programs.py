"""GET /api/money-programs: resident incentives, deductions, STR fees, and boat/gun licenses."""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import money_programs as mp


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

    monkeypatch.setattr(mp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(mp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/money-programs", params=params)

    return asyncio.run(go())


ROW_BOAT = {
    "jurisdiction_id": "atlanta_1304000",
    "program_key": "boat_registration",
    "program_name": "Georgia boat registration (Georgia DNR Wildlife Resources)",
    "category": "boat_license",
    "sections": ["money", "entertainment"],
    "scope": "state",
    "summary": "Register or renew a vessel in Georgia.",
    "eligibility": "Georgia vessel owners.",
    "fees_text": "Under 16 feet $35.",
    "steps": ["Register online."],
    "documents": ["Proof of ownership."],
    "portal_url": "https://vessel.gooutdoorsgeorgia.com/Vessel/CustomerLookup.aspx",
    "source_url": "https://georgiawildlife.com/boating/registration",
    "phone": "1-800-366-2661",
    "checked_date": dt.date(2026, 12, 7),
    "stale": False,
    "notes": None,
    "state_code": "GA",
    "state": "Georgia",
}


def test_returns_rows_filtered_by_section(monkeypatch):
    conn = _Conn([ROW_BOAT])
    r = _get(monkeypatch, conn, {"jurisdiction_id": "atlanta_1304000", "section": "entertainment"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["items"][0]["sections"] == ["money", "entertainment"]
    assert body["items"][0]["checked_date"] == "2026-12-07"
    assert conn.calls[0][1][:2] == ("atlanta_1304000", "entertainment")


def test_rejects_invalid_section(monkeypatch):
    r = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "atlanta_1304000", "section": "invalid"})
    assert r.status_code == 422


def test_rejects_invalid_jurisdiction_id(monkeypatch):
    r = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "bad id!"})
    assert r.status_code == 422


def test_no_row_is_empty_with_note(monkeypatch):
    body = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "x_0100000"}).json()
    assert body["available"] is True and body["items"] == [] and "No checked" in body["note"]


def test_unpublished_relation_is_not_available(monkeypatch):
    body = _get(monkeypatch, _Conn(missing=True), {"jurisdiction_id": "x_0100000"}).json()
    assert body["available"] is False and body["items"] == [] and body["note"] == "Not available yet."
