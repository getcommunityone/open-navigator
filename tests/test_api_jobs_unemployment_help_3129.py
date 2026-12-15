"""GET /api/jobs/unemployment-help (#3129): a state's claim link and phone, or null. No warehouse: a fake pool.

The rows below are test-only stand-ins (example.org links, 555 numbers); nothing here is served.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import jobs_unemployment as ju


class _Conn:
    def __init__(self, row=None, missing=False, broken=False):
        self.row = row
        self.missing = missing
        self.broken = broken
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("connection lost")
        return self.row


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

    monkeypatch.setattr(ju, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ju.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/jobs/unemployment-help", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "state_code": "ZZ", "state": "Testland", "claim_url": "https://claims.example.org", "claim_phone": "555-0100",
        "info_url": "https://info.example.org", "source_url": "https://source.example.org", "source_updated_at": date(2026, 7, 1),
    }
    base.update(kw)
    return base


def test_returns_the_state_row(monkeypatch) -> None:
    conn = _Conn(row=_row())
    r = _get(monkeypatch, conn, {"state": "zz"})
    assert r.status_code == 200
    assert r.json() == {
        "state_code": "ZZ", "state": "Testland", "claim_url": "https://claims.example.org", "claim_phone": "555-0100",
        "info_url": "https://info.example.org", "source_url": "https://source.example.org", "source_updated_at": "2026-07-01",
    }
    sql, params = conn.calls[0]
    assert "FROM state_unemployment_help" in sql and params == ("ZZ",)


def test_null_when_the_state_has_no_row(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(row=None), {"state": "ZZ"})
    assert r.status_code == 200 and r.json() is None


def test_null_when_the_table_is_not_published(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True), {"state": "ZZ"})
    assert r.status_code == 200 and r.json() is None


def test_state_is_required_and_checked(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {}).status_code == 422
    assert _get(monkeypatch, _Conn(), {"state": "Testland"}).status_code == 400


def test_non_web_links_are_dropped_and_a_row_with_nothing_to_file_with_is_null() -> None:
    got = ju.to_help(_row(claim_url="javascript:alert(1)", info_url="ftp://x", source_url=" "))
    assert got is not None and got.claim_url is None and got.info_url is None and got.source_url is None
    assert got.claim_phone == "555-0100"
    assert ju.to_help(_row(claim_url="", claim_phone="  ")) is None


def test_a_database_failure_is_503_not_null(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(broken=True), {"state": "ZZ"})
    assert r.status_code == 503
