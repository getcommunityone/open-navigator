"""#2375: GET /api/health-centers/nearby?zip= around a ZIP centroid. The pool is mocked; rows are test-only."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import health_centers_nearby as hcn


class _Conn:
    def __init__(self, centroid=None, rows=None, missing=False):
        self.centroid = centroid
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("zip_centroid")
        return self.centroid

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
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


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(hcn, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(hcn.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/health-centers/nearby", params=params)

    return asyncio.run(go())


ROW = {
    "resource_id": "hrsa:test-1",
    "name": "Test Community Health Center",
    "resource_type": "health_center",
    "service_tags": ["health_care"],
    "address": "1 Test St",
    "where_inside": None,
    "city": "Testville",
    "state_code": "AL",
    "zip": "35401",
    "phone": "555-0100",
    "website_url": None,
    "latitude": 33.2,
    "longitude": -87.5,
    "location_withheld": False,
    "jurisdiction_id": None,
    "is_faith_based": None,
    "faith_affiliation": None,
    "source": "hrsa",
    "source_url": "https://data.hrsa.gov/data/download",
    "attribution": "HRSA",
    "last_updated_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
    "distance_miles": 1.234,
    "total": 1,
}


def test_nearest_health_centers_around_the_zip_centroid(monkeypatch) -> None:
    conn = _Conn(centroid={"latitude": 33.21, "longitude": -87.56}, rows=[ROW])
    body = _get(monkeypatch, conn, {"zip": "35401", "limit": 3}).json()
    assert body["available"] is True and body["total"] == 1
    assert body["items"][0]["name"] == "Test Community Health Center"
    assert body["items"][0]["distance_miles"] == 1.2
    assert conn.calls[0] == (hcn.CENTROID_SQL, ("35401",))
    sql, params = conn.calls[1]
    assert "service_tags @>" in sql and "ORDER BY distance_miles" in sql
    assert list(params) == [33.21, -87.56, hcn.DEFAULT_RADIUS_MILES, ["health_care"], 3]


def test_unknown_zip_is_said_not_guessed(monkeypatch) -> None:
    conn = _Conn(centroid=None)
    body = _get(monkeypatch, conn, {"zip": "00000"}).json()
    assert body["available"] is True and body["items"] == [] and "ZIP" in body["note"]
    assert len(conn.calls) == 1  # no search around a made-up point


def test_no_centers_in_range_points_to_211(monkeypatch) -> None:
    body = _get(
        monkeypatch,
        _Conn(centroid={"latitude": 40.0, "longitude": -100.0}),
        {"zip": "69001"},
    ).json()
    assert body["items"] == [] and "211" in body["note"]


def test_missing_zip_table_is_unavailable(monkeypatch) -> None:
    resp = _get(monkeypatch, _Conn(missing=True), {"zip": "35401"})
    assert resp.status_code == 200 and resp.json()["available"] is False


def test_bad_zip_is_400(monkeypatch) -> None:
    for bad in ("3540", "35401-1234", "abcde"):
        assert _get(monkeypatch, _Conn(), {"zip": bad}).status_code == 400


def test_route_is_on_the_app() -> None:
    from api.main import app

    assert any(
        getattr(r, "path", "") == "/api/health-centers/nearby" for r in app.routes
    )
