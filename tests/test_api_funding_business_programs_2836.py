"""GET /api/funding/business-programs (#2836): government programs that help businesses."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import funding_grants as fg


class _Conn:
    def __init__(self, rows=(), missing=False):
        self.rows, self.missing, self.calls = list(rows), missing, []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append(params)
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    def acquire(self):
        return self


def _get(monkeypatch, conn: _Conn, **params) -> httpx.Response:
    async def pool():
        return conn

    monkeypatch.setattr(fg, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(fg.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/funding/business-programs", params=params)

    return asyncio.run(go())


ROW = {
    "program_id": "p1", "name": "A center", "agency": "An agency", "level": "state", "description": "What it is.",
    "website_url": "https://example.org/", "as_of": datetime(2026, 12, 24, 15, 0, tzinfo=UTC),
}


def test_a_state_is_upper_cased_and_its_programs_come_back(monkeypatch):
    conn = _Conn([ROW])
    body = _get(monkeypatch, conn, state="al").json()
    assert conn.calls == [("AL",)]
    assert body["as_of"].startswith("2026-12-24")
    assert body["items"] == [{k: v for k, v in ROW.items() if k != "as_of"}]


def test_no_state_asks_for_federal_programs_only(monkeypatch):
    conn = _Conn([])
    assert _get(monkeypatch, conn).json() == {"as_of": None, "items": []}
    assert conn.calls == [(None,)]


def test_a_missing_table_is_an_empty_list(monkeypatch):
    r = _get(monkeypatch, _Conn(missing=True), state="AL")
    assert r.status_code == 200 and r.json() == {"as_of": None, "items": []}


@pytest.mark.parametrize("state", ["Alabama", "A1"])
def test_a_bad_state_is_refused(monkeypatch, state):
    assert _get(monkeypatch, _Conn(), state=state).status_code == 422
