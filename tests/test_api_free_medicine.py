"""#2945: GET /api/health/free-medicine over public.patient_assistance_grant. The pool is mocked; rows are test-only."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import free_medicine as fm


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
            raise RuntimeError("down")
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

    monkeypatch.setattr(fm, "get_db_pool", pool)
    fm._cache.clear()
    app = FastAPI()
    app.include_router(fm.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/health/free-medicine", params=params or {})

    return asyncio.run(go())


LOADED = datetime(2026, 12, 14, 3, 0, tzinfo=timezone.utc)
ROWS = [
    {
        "grantor_ein": "000000001",
        "grantor_name": "TEST PATIENT FOUNDATION",
        "tax_year": 2023,
        "amount": 1_000_000,
        "grant_lines": 2,
        "source_url": "https://example.org/return-1.xml",
        "as_of": LOADED,
    },
    {
        "grantor_ein": "000000002",
        "grantor_name": "TEST CARES",
        "tax_year": 2022,
        "amount": None,
        "grant_lines": 1,
        "source_url": None,
        "as_of": LOADED,
    },
]


def test_items_per_program_and_year_with_year_as_string(monkeypatch) -> None:
    conn = _Conn(ROWS)
    body = _get(monkeypatch, conn).json()
    assert body["available"] is True and body["as_of"] == LOADED.isoformat()
    first, second = body["items"]
    assert first == {
        "grantor_ein": "000000001",
        "grantor_name": "TEST PATIENT FOUNDATION",
        "company_name": None,  # never guessed from the program name
        "tax_year": "2023",
        "amount": 1_000_000,
        "grant_lines": 2,
        "source_url": "https://example.org/return-1.xml",
    }
    assert second["amount"] is None  # a missing amount stays missing
    assert "drug prices" in body["how_valued"] and body["state_note"] is None
    sql, params = conn.calls[0]
    assert "FROM patient_assistance_grant" in sql and params == (
        None,
        None,
        fm.DEFAULT_LIMIT,
    )


def test_state_and_tax_year_filters(monkeypatch) -> None:
    conn = _Conn([])
    body = _get(
        monkeypatch, conn, {"state": "va", "tax_year": "2023", "limit": 5}
    ).json()
    assert conn.calls[0][1] == ("VA", 2023, 5)
    assert body["state_code"] == "VA" and body["tax_year"] == "2023"
    assert body["items"] == [] and body["available"] is True
    assert body["state_note"]  # a state view says it is partial


def test_bad_parameters_are_400(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"state": "Virginia"}).status_code == 400
    assert _get(monkeypatch, _Conn(), {"tax_year": "23"}).status_code == 400


def test_relation_not_published_is_unavailable_not_an_error(monkeypatch) -> None:
    resp = _get(monkeypatch, _Conn(missing=True))
    assert resp.status_code == 200
    assert resp.json()["available"] is False and resp.json()["items"] == []


def test_database_down_is_503(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(broken=True)).status_code == 503


def test_route_is_on_the_app() -> None:
    from api.main import app

    assert any(
        getattr(r, "path", "") == "/api/health/free-medicine" for r in app.routes
    )
