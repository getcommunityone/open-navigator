"""GET /api/funding/funders (#2838): who funds job and workforce nonprofits in a state."""
from __future__ import annotations

import asyncio
from datetime import date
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
            return await c.get("/api/funding/funders", params={"topic": "jobs-and-workforce", "state": "AL", **params})

    return asyncio.run(go())


def _row(funders: int) -> dict[str, Any]:
    return {
        "grantor_ein": "000000001", "grantor_name": "A FOUNDATION", "total_amount": 100, "grant_count": 2,
        "latest_tax_year": 2024, "sample_source_url": "https://example.org/filing.xml", "funder_count": funders,
        "all_grants": 9, "first_year": 2023, "last_year": 2025, "as_of": date(2026, 12, 1),
        "accepts_unsolicited": True, "deadline_text": "No deadline", "restriction_text": None,
        "application_tax_year": 2024, "application_source_url": "https://example.org/pf.xml",
    }


def test_funders_come_back_with_years_as_strings(monkeypatch):
    conn = _Conn([_row(5)])
    body = _get(monkeypatch, conn, state="al").json()
    assert conn.calls == [("jobs-and-workforce", "AL", fg.FUNDERS_LIMIT)]
    assert (body["first_tax_year"], body["latest_tax_year"], body["as_of"]) == ("2023", "2025", "2026-12-01")
    assert body["items"] == [
        {"grantor_ein": "000000001", "grantor_name": "A FOUNDATION", "total_amount": 100.0, "grant_count": 2,
         "latest_tax_year": "2024", "source_url": "https://example.org/filing.xml",
         "accepts_unsolicited": True, "deadline_text": "No deadline", "restriction_text": None,
         "application_source_url": "https://example.org/pf.xml", "application_tax_year": "2024"}
    ]


def test_too_few_funders_gives_the_counts_and_no_ranking(monkeypatch):
    body = _get(monkeypatch, _Conn([_row(4)])).json()
    assert body["items"] == [] and body["funder_count"] == 4 and body["grant_count"] == 9


@pytest.mark.parametrize("conn", [_Conn(), _Conn(missing=True)])
def test_no_data_is_an_empty_answer(monkeypatch, conn):
    body = _get(monkeypatch, conn).json()
    assert body["items"] == [] and body["funder_count"] == 0 and body["as_of"] is None


@pytest.mark.parametrize("params", [{"state": "Alabama"}, {"state": ""}, {"topic": "housing"}])
def test_other_values_are_refused(monkeypatch, params):
    assert _get(monkeypatch, _Conn(), **params).status_code == 422
