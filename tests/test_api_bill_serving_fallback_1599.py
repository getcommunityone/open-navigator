"""#1599: the bill page reads ``bill_serving`` when the full ``bills`` mart isn't published (Neon).

No warehouse: a fake pool. Rows are test-only stand-ins.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import bills_neon as bn

UID = "e20417e8fa2656bc55d99b5f4d58c8a9"


def _bill(**kw: Any) -> dict:
    base = {
        "bill_uid": UID, "identifier": "HB 1", "title": "A test bill", "classification": ["bill"],
        "latest_action_description": "Read first time", "latest_action_date": date(2026, 3, 3),
        "session_identifier": "2026", "session_name": "2026 Regular Session", "jurisdiction_id": "j1",
        "state_code": "ZZ", "jurisdiction_name": "Testland",
    }
    base.update(kw)
    return base


class _Conn:
    def __init__(self, tables: set[str], row: dict | None = None):
        self.tables = tables
        self.row = row
        self.sql: list[str] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.sql.append(sql)
        for t in ("bills", "bill_serving"):
            if f"FROM {t} b" in sql and t not in self.tables:
                raise asyncpg.exceptions.UndefinedTableError(f'relation "{t}" does not exist')
        return self.row

    async def fetch(self, sql: str, *params: Any):
        if "bill_sponsorship" not in self.tables:
            raise asyncpg.exceptions.UndefinedTableError("bill_sponsorship")
        return []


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


def _get(monkeypatch, conn: _Conn, bill_id: str = UID) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(bn, "get_pool", pool)
    app = FastAPI()
    app.include_router(bn.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/bills/{bill_id}")

    return asyncio.run(go())


def test_reads_bills_when_it_is_there(monkeypatch) -> None:
    conn = _Conn({"bills", "bill_serving"}, _bill())
    r = _get(monkeypatch, conn)
    assert r.status_code == 200, r.text
    assert r.json()["bill_number"] == "HB 1" and r.json()["sponsors"] == []
    assert len(conn.sql) == 1 and "FROM bills b" in conn.sql[0]


def test_falls_back_to_bill_serving_on_neon(monkeypatch) -> None:
    conn = _Conn({"bill_serving"}, _bill())
    r = _get(monkeypatch, conn)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["bill_id"] == UID and body["title"] == "A test bill" and body["state"] == "ZZ"
    assert body["latest_action_date"] == "2026-03-03"
    assert "FROM bills b" in conn.sql[0] and "FROM bill_serving b" in conn.sql[1]


def test_a_bill_not_in_the_slim_table_is_404(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn({"bill_serving"}, None))
    assert r.status_code == 404


def test_state_and_number_lookup_also_falls_back(monkeypatch) -> None:
    conn = _Conn({"bill_serving"}, _bill())
    r = _get(monkeypatch, conn, "zz-HB 1")
    assert r.status_code == 200
    assert "b.state_code = $1 AND b.identifier = $2" in conn.sql[1]


def test_a_missing_jurisdictions_table_does_not_trigger_the_fallback(monkeypatch) -> None:
    class _NoJurisdictions(_Conn):
        async def fetchrow(self, sql: str, *params: Any):
            self.sql.append(sql)
            raise asyncpg.exceptions.UndefinedTableError('relation "jurisdictions" does not exist')

    conn = _NoJurisdictions({"bills", "bill_serving"}, _bill())
    assert _get(monkeypatch, conn).status_code == 500
    assert len(conn.sql) == 1


def test_neither_table_still_errors(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(set(), _bill()))
    assert r.status_code == 500
