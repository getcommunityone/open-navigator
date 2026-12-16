"""Places filters that work: minimum population, has a website, and the real total (#4145). The DB is recorded."""

from __future__ import annotations

import asyncio
import re
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, search_postgres

PLACE_ROW = {
    "name": "Testville", "type": "city", "state_code": "AL", "state": "Alabama", "county": "Test County",
    "geoid": "0100001", "population": 60000, "latitude": None, "longitude": None, "website_url": "https://example.gov",
    "jurisdiction_id": "muni_1", "district_function_code": None, "district_function": None, "is_tracked": None,
    "tracked_rank": 0, "score": 1.0,
}  # fmt: skip


class _Conn:
    def __init__(self, total: int | Exception = 0):
        self.calls: list[tuple[str, tuple]] = []
        self.total = total

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return [PLACE_ROW]

    async def fetchval(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if isinstance(self.total, Exception):
            raise self.total
        return self.total

    async def fetchrow(self, sql: str, *params: Any):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Acq:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *_):
                return None

        return _Acq()


@pytest.fixture
def db(monkeypatch):
    search._count_cache.clear()
    search._count_cache_ttl.clear()

    def use(total: int | Exception = 0) -> _Conn:
        conn = _Conn(total)

        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(search_postgres, "get_db_pool", pool)
        return conn

    yield use
    search._count_cache.clear()
    search._count_cache_ttl.clear()


def _get(**params) -> httpx.Response:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search/", params={"types": "jurisdictions", **params})

    return asyncio.run(go())


def _where(sql: str) -> str:
    """The filters of a query, without its column list."""
    return re.sub(r"\s+", " ", sql.split("WHERE", 1)[1].split("ORDER BY")[0].split(") r")[0]).strip()


def test_filters_reach_the_list_and_the_count_alike(db):
    conn = db(1010)
    body = _get(state="AL", min_population=50000, has_website="true").json()
    (count_sql, count_params), (list_sql, list_params) = sorted(conn.calls, key=lambda c: "count(*)" not in c[0])
    for sql in (count_sql, list_sql):
        assert "population >= $2" in sql
        assert "NULLIF(btrim(website_url), '') IS NOT NULL" in sql
    assert _where(count_sql) == _where(list_sql)
    assert count_params == ("AL", 50000)
    assert list_params[:2] == ("AL", 50000)
    assert body["filters"]["min_population"] == 50000
    assert body["filters"]["has_website"] is True


def test_the_total_and_pages_are_the_real_ones(db):
    db(1010)
    body = _get(state="AL", limit=20, page=2).json()
    assert body["total_results"] == 1010
    assert body["type_totals"]["jurisdictions"] == 1010
    assert body["pagination"]["total_pages"] == 51
    assert body["pagination"]["has_next"] is True


def test_each_filter_set_has_its_own_cached_count(db):
    conn = db(5)
    _get(state="AL", min_population=10000)
    _get(state="AL", min_population=10000)
    _get(state="AL", min_population=50000)
    _get(state="AL", has_website="true")
    assert sum("count(*)" in sql for sql, _ in conn.calls) == 3


def test_a_failed_count_is_left_out_not_zero(db):
    db(RuntimeError("down"))
    assert "jurisdictions" not in _get(state="AL").json()["type_totals"]


def test_no_filter_adds_no_condition(db):
    conn = db(3)
    body = _get(state="AL", min_population=0).json()
    assert all("population >=" not in sql and "btrim(website_url)" not in sql for sql, _ in conn.calls)
    assert body["filters"]["min_population"] is None
    assert body["filters"]["has_website"] is None


def test_districts_have_no_population_so_a_minimum_leaves_them_out(db):
    conn = db(0)
    _get(jurisdiction_levels="city,special_district", min_population=10000)
    assert conn.calls and all("FROM special_districts" not in sql for sql, _ in conn.calls)
    conn.calls.clear()
    body = _get(jurisdiction_levels="special_district", min_population=10000).json()
    assert conn.calls == []
    assert body["total_results"] == 0


def test_has_website_applies_to_districts_too(db):
    conn = db(1)
    _get(jurisdiction_levels="special_district", has_website="true")
    assert conn.calls
    for sql, _ in conn.calls:
        assert "FROM special_districts" in sql and "NULLIF(btrim(website_url), '') IS NOT NULL" in sql


def test_a_mixed_search_runs_no_extra_count(db, monkeypatch):
    conn = db(1)

    async def none(*_a, **_k):
        return []

    monkeypatch.setattr(search_postgres, "search_questions_pg", none)
    _get(types="jurisdictions,questions", q="water")
    assert not any("count(*)" in sql and "FROM jurisdictions" in sql for sql, _ in conn.calls)


def test_a_negative_minimum_is_refused(db):
    db(0)
    assert _get(min_population=-1).status_code == 422
