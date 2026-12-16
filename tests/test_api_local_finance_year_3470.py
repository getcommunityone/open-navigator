"""GET /api/local-finance takes an optional fiscal ``year`` (#3470).

The DB layer is mocked: ``get_db_pool`` is patched with a fake pool whose
connection records every SQL call and answers from an in-memory table of rows
keyed by (gov_type, fiscal_year). The rows are test fixtures only; no served
code path reads them.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.routes import local_finance

PATH = "/api/local-finance"


def _row(gov_type: str, name: str, fiscal_year: int) -> dict[str, Any]:
    return {
        "jurisdiction_finance_id": f"{gov_type}-{fiscal_year}",
        "jurisdiction_name": name,
        "gov_type": gov_type,
        "state_code": "AL",
        "state": "Alabama",
        "fiscal_year": fiscal_year,
        "population": 1,
        "total_taxes": 10,
        "property_tax": 1,
        "sales_tax": 2,
        "other_taxes": 7,
        "taxes_per_capita": 10.0,
        "total_expenditure": 100,
        "direct_expenditure": 90,
    }


class _FakeConn:
    """Answers like the real SQL: filter by gov_type and the optional year, newest first."""

    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        year = params[-1]
        if "gov_type = 'city'" in sql:
            kind = "city"
        elif "gov_type = 'county'" in sql:
            kind = "county"
        elif "gov_type = 'state'" in sql:
            kind = "state"
        elif "gov_type = 'school_district'" in sql:
            kind = "school_district"
        else:
            kind = None  # the any-government fallback
        hits = [
            r
            for r in self.rows
            if (kind is None or r["gov_type"] == kind)
            and (year is None or r["fiscal_year"] == year)
        ]
        hits.sort(key=lambda r: r["fiscal_year"], reverse=True)
        return hits[0] if hits else None

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return []


class _Acquire:
    def __init__(self, conn: _FakeConn):
        self.conn = conn

    async def __aenter__(self) -> _FakeConn:
        return self.conn

    async def __aexit__(self, *_exc: object) -> None:
        return None


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def client(monkeypatch):
    def make(rows: list[dict[str, Any]]):
        conn = _FakeConn(rows)

        async def fake_pool():
            return _FakePool(conn)

        monkeypatch.setattr(local_finance, "get_db_pool", fake_pool)
        app = FastAPI()
        app.include_router(local_finance.router)

        def get(params: dict[str, Any]) -> httpx.Response:
            async def go() -> httpx.Response:
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://test"
                ) as c:
                    return await c.get(PATH, params=params)

            return asyncio.run(go())

        return get, conn

    return make


TWO_YEARS = [
    _row("city", "Tuscaloosa", 2023),
    _row("city", "Tuscaloosa", 2024),
    _row("state", "Alabama", 2023),
]


def test_no_year_serves_the_latest_and_passes_null_year(client):
    get, conn = client(TWO_YEARS)
    r = get({"state": "AL", "city": "Tuscaloosa"})
    assert r.status_code == 200
    body = r.json()
    assert body["fiscal_year"] == "2024"  # a string at the wire
    assert body["note"].startswith("Latest available data: fiscal year 2024.")
    assert conn.calls[0][1][-1] is None


def test_year_selects_that_fiscal_year(client):
    get, conn = client(TWO_YEARS)
    r = get({"state": "AL", "city": "Tuscaloosa", "year": "2023"})
    assert r.status_code == 200
    body = r.json()
    assert body["fiscal_year"] == "2023"
    assert body["matched"] is True
    assert body["note"].startswith("Fiscal year 2023, as asked.")
    sql, params = conn.calls[0]
    assert params[-1] == 2023  # bound as an integer
    assert "fiscal_year = $3::int" in sql


def test_year_cascade_stays_in_that_year(client):
    # 2023 exists only at state level for the county ask: fall back to the
    # state's 2023 row, never to the city's other year.
    get, _ = client(TWO_YEARS)
    r = get({"state": "AL", "county": "Tuscaloosa", "year": "2023"})
    assert r.status_code == 200
    body = r.json()
    assert body["level"] == "state"
    assert body["matched"] is False
    assert body["fiscal_year"] == "2023"


def test_year_with_no_row_anywhere_is_404_not_another_year(client):
    get, _ = client(TWO_YEARS)
    r = get({"state": "AL", "city": "Tuscaloosa", "year": "2019"})
    assert r.status_code == 404
    assert "fiscal year 2019" in r.json()["detail"]


def test_forced_level_with_missing_year_is_404(client):
    get, _ = client(TWO_YEARS)
    r = get({"state": "AL", "level": "state", "year": "2019"})
    assert r.status_code == 404
    assert "fiscal year 2019" in r.json()["detail"]


def test_any_government_fallback_stays_in_the_year(client):
    # No state row for 2024: the existing any-government fallback (built for
    # DC) answers, and only from 2024 rows.
    get, conn = client(TWO_YEARS)
    r = get({"state": "AL", "level": "state", "year": "2024"})
    assert r.status_code == 200
    assert r.json()["fiscal_year"] == "2024"
    assert all(
        p[-1] == 2024
        for _sql, p in conn.calls
        if "jurisdiction_finance_category" not in _sql
    )


@pytest.mark.parametrize("bad", ["24", "2024.0", "abcd", "20245"])
def test_bad_year_is_400(client, bad):
    get, conn = client(TWO_YEARS)
    r = get({"state": "AL", "city": "Tuscaloosa", "year": bad})
    assert r.status_code == 400
    assert conn.calls == []


def test_combined_route_is_unchanged_and_ignores_year(client):
    _get, conn = client(TWO_YEARS)

    async def go():
        app = FastAPI()
        app.include_router(local_finance.router)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            return await c.get(
                PATH + "/combined", params={"state": "AL", "city": "Tuscaloosa"}
            )

    asyncio.run(go())
    assert conn.calls, "combined route should query"
    finance_calls = [
        p for sql, p in conn.calls if "jurisdiction_finance_category" not in sql
    ]
    assert finance_calls
    assert all(p[-1] is None for p in finance_calls)
