"""GET /api/ordinances/{ordinance_uid} (CORE-1.1.3, #237): one ordinance's text, status and amendments."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import ordinances as od

UID = "0" * 32


class _Conn:
    def __init__(self, row=None, amendments=None, missing=False, broken=False):
        self.row = row
        self.amendments = amendments or []
        self.missing = missing
        self.broken = broken
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def _check(self):
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("connection reset")

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._check()
        return self.row

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._check()
        return self.amendments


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


def _get(monkeypatch, conn: _Conn, uid: str = UID) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(od, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(od.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/ordinances/{uid}")

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    # A test fixture, not a real ordinance.
    base = {
        "ordinance_uid": UID, "jurisdiction_id": "example_city__0100000", "platform_code": "legistar",
        "identifier": "ORD-2026-01", "title": "An example ordinance", "status": "signed", "status_raw": "Signed by Mayor",
        "full_text": "Section 1. Example text.", "source_url": "https://example.gov/ord/1",
        "introduced_date": date(2026, 1, 5), "final_action_date": date(2026, 2, 2),
    }
    base.update(kw)
    return base


def _amendment(**kw) -> dict[str, Any]:
    base = {"amendment_uid": "a1", "identifier": "Amendment A", "description": "Strikes section 2.",
            "amended_date": date(2026, 1, 20), "source_url": "https://example.gov/ord/1/a"}
    base.update(kw)
    return base


def test_detail_serves_text_status_and_amendments_with_sources(monkeypatch) -> None:
    conn = _Conn(row=_row(), amendments=[_amendment(), _amendment(amendment_uid="a2", amended_date=None, identifier=" ")])
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["ordinance"] == {
        "ordinance_uid": UID, "jurisdiction_id": "example_city__0100000", "platform_code": "legistar",
        "identifier": "ORD-2026-01", "title": "An example ordinance", "status": "signed", "status_raw": "Signed by Mayor",
        "full_text": "Section 1. Example text.", "source_url": "https://example.gov/ord/1",
        "introduced_date": "2026-01-05", "final_action_date": "2026-02-02",
    }
    assert [a["amendment_uid"] for a in body["amendments"]] == ["a1", "a2"]
    assert body["amendments"][0]["amended_date"] == "2026-01-20"
    assert body["amendments"][1]["identifier"] is None and body["amendments"][1]["amended_date"] is None
    assert all(a["source_url"] for a in body["amendments"])
    assert conn.calls[0] == (od._ORDINANCE_SQL, (UID,)) and conn.calls[1] == (od._AMENDMENTS_SQL, (UID,))


def test_an_unmapped_status_stays_null_with_the_source_status_kept(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(row=_row(status=None, status_raw="Adopted", full_text="  "))).json()
    assert body["ordinance"]["status"] is None and body["ordinance"]["status_raw"] == "Adopted"
    assert body["ordinance"]["full_text"] is None  # blank text is shown as missing, not as an empty ordinance


def test_unknown_uid_is_404_and_skips_the_amendments(monkeypatch) -> None:
    conn = _Conn(row=None)
    assert _get(monkeypatch, conn).status_code == 404
    assert len(conn.calls) == 1


def test_unpublished_relations_are_an_explicit_unavailable_state(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200
    assert r.json() == {"available": False, "ordinance": None, "amendments": []}


def test_a_database_failure_is_503(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(broken=True)).status_code == 503


def test_amendments_are_ordered_oldest_first_in_sql() -> None:
    assert "ORDER BY amended_date NULLS LAST, amendment_uid" in od._AMENDMENTS_SQL
    assert "FROM ordinances" in od._ORDINANCE_SQL and "WHERE ordinance_uid = $1" in od._ORDINANCE_SQL
