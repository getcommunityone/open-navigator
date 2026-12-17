"""Special districts narrowed to one county on /jurisdictions (#2927). No warehouse: the DB is recorded."""

from __future__ import annotations

import asyncio
import re
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import search, search_postgres

DISTRICT_ROW = {
    "name": "Example Fire Protection District", "type": "special_district", "state_code": "IL",
    "state": "Illinois", "county": "Example County", "geoid": None, "population": None, "latitude": None,
    "longitude": None, "website_url": None, "jurisdiction_id": "special_district_00000000000001",
    "district_function_code": "24", "district_function": "Fire Protection", "is_tracked": False,
    "tracked_rank": 1, "score": 1.0,
}  # fmt: skip


class _Conn:
    def __init__(self, rows: list[dict[str, Any]] | None = None):
        self.calls: list[tuple[str, tuple]] = []
        self.rows = rows or []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.rows if "FROM special_districts" in sql else []

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return 0

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    class _Acq:
        def __init__(self, conn):
            self.conn = conn

        async def __aenter__(self):
            return self.conn

        async def __aexit__(self, *_):
            return None

    def acquire(self):
        return self._Acq(self.conn)


def _patch(monkeypatch, rows=None) -> _Conn:
    conn = _Conn(rows)

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    return conn


def _placeholders_match(sql: str, params: tuple) -> bool:
    used = {int(n) for n in re.findall(r"\$(\d+)", sql)}
    return used == set(range(1, len(params) + 1))


def test_county_filter_reads_districts_only_with_every_param_used(monkeypatch):
    conn = _patch(monkeypatch)
    asyncio.run(
        search_postgres.search_jurisdictions_pg(
            None, "IL", None, ["special_district"], limit=5, district_county_id="county_17031"
        )
    )
    sql, params = conn.calls[0]
    assert "FROM special_districts" in sql and "FROM jurisdictions" not in sql
    assert "county_jurisdiction_id = $" in sql
    assert "county_17031" in params
    assert _placeholders_match(sql, params)


def test_county_filter_alone_still_returns_districts_only(monkeypatch):
    conn = _patch(monkeypatch)
    asyncio.run(
        search_postgres.search_jurisdictions_pg(
            "fire", None, None, ["city", "special_district"], limit=5,
            district_functions=["24"], district_county_id="county_17031",
        )
    )  # fmt: skip
    sql, params = conn.calls[0]
    assert "FROM jurisdictions" not in sql
    assert "district_function_code = ANY(" in sql and "county_jurisdiction_id = $" in sql
    assert _placeholders_match(sql, params)


def test_blank_county_is_no_filter(monkeypatch):
    conn = _patch(monkeypatch)
    asyncio.run(search_postgres.search_jurisdictions_pg("Springfield", None, None, None, limit=2, district_county_id="  "))
    sql, _ = conn.calls[0]
    assert "county_jurisdiction_id" not in sql
    assert "FROM jurisdictions" in sql


def _get(params: dict) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search/", params=params)

    return asyncio.run(go())


def test_search_echoes_the_county_and_names_it_from_the_districts(monkeypatch):
    _patch(monkeypatch, rows=[DISTRICT_ROW])
    resp = _get({"types": "jurisdictions", "state": "IL", "jurisdiction_levels": "special_district",
                 "district_county": "county_17031"})  # fmt: skip
    assert resp.status_code == 200
    body = resp.json()
    assert body["filters"]["district_county"] == "county_17031"
    assert body["filters"]["district_county_name"] == "Example County"
    assert [j["title"] for j in body["results"]["jurisdictions"]] == ["Example Fire Protection District"]


def test_no_districts_means_no_county_name(monkeypatch):
    _patch(monkeypatch, rows=[])
    body = _get({"types": "jurisdictions", "jurisdiction_levels": "special_district",
                 "district_county": "county_99999"}).json()  # fmt: skip
    assert body["filters"]["district_county"] == "county_99999"
    assert body["filters"]["district_county_name"] is None


def test_without_the_filter_the_name_is_null(monkeypatch):
    _patch(monkeypatch, rows=[DISTRICT_ROW])
    body = _get({"types": "jurisdictions", "jurisdiction_levels": "special_district"}).json()
    assert body["filters"]["district_county"] is None
    assert body["filters"]["district_county_name"] is None
