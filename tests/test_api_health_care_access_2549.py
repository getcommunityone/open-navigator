"""Tests for GET /api/health-care-access (#2549)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import health_care_access as route


class _FakeConn:
    def __init__(self, rows=None, exc=None):
        self.rows = rows or []
        self.exc = exc
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *args):
        self.calls.append((sql, args))
        if self.exc is not None:
            raise self.exc
        return self.rows


class _Acquire:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, *_):
        return False


class _FakePool:
    def __init__(self, conn: _FakeConn):
        self._conn = conn

    def acquire(self):
        return _Acquire(self._conn)


def _client(monkeypatch: pytest.MonkeyPatch, conn: _FakeConn) -> TestClient:
    monkeypatch.setattr(route, "get_db_pool", AsyncMock(return_value=_FakePool(conn)))
    app = FastAPI()
    app.include_router(route.router)
    return TestClient(app)


def test_state_filter_serializes_decimals_dates_and_preserves_nulls(monkeypatch):
    conn = _FakeConn(
        rows=[
            {
                "county_fips": "01125",
                "county_jurisdiction_id": "tuscaloosa_county_01125",
                "state_code": "AL",
                "state": "Alabama",
                "county_name": "Tuscaloosa County",
                "population": 227036,
                "hospitals": 2,
                "health_centers": 5,
                "dentists": None,  # missing source stays null, never 0
                "mental_health_facilities": 4,
                "addiction_facilities": 3,
                "hospitals_per_100k": Decimal("0.88"),
                "health_centers_per_100k": Decimal("2.20"),
                "dentists_per_100k": None,
                "mental_health_facilities_per_100k": Decimal("1.76"),
                "addiction_facilities_per_100k": Decimal("1.32"),
                "measures_available": 4,
                "health_care_access_index": Decimal("62.5"),
                "sources_as_of": date(2026, 12, 8),
            }
        ]
    )
    res = _client(monkeypatch, conn).get("/api/health-care-access?state=al")
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is True
    assert body["state_code"] == "AL"
    assert len(body["counties"]) == 1
    row = body["counties"][0]
    assert row["dentists"] is None
    assert row["dentists_per_100k"] is None
    assert row["hospitals_per_100k"] == 0.88
    assert row["health_care_access_index"] == 62.5
    assert row["sources_as_of"] == "2026-12-08"
    assert conn.calls[0][1] == ("AL",)


def test_omitted_state_returns_all_counties(monkeypatch):
    conn = _FakeConn(rows=[])
    res = _client(monkeypatch, conn).get("/api/health-care-access")
    assert res.status_code == 200
    assert res.json() == {"available": True, "state_code": None, "counties": []}
    assert conn.calls[0][1] == ()


def test_unpublished_table_returns_available_false(monkeypatch):
    conn = _FakeConn(exc=asyncpg.exceptions.UndefinedTableError("county_health_care_access"))
    res = _client(monkeypatch, conn).get("/api/health-care-access?state=AL")
    assert res.status_code == 200
    assert res.json() == {"available": False, "state_code": "AL", "counties": []}


def test_invalid_state_returns_422(monkeypatch):
    conn = _FakeConn()
    res = _client(monkeypatch, conn).get("/api/health-care-access?state=Alabama")
    assert res.status_code == 422
    assert conn.calls == []
