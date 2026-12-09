"""GET /api/job-resources/points (#2709): placed American Job Centers for the Jobs and workforce map."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import job_resources as sp


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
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

    monkeypatch.setattr(sp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(sp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/job-resources/points", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "resource_id": "ajc:1", "name": "Tuscaloosa Career Center", "resource_type": "american_job_center_comprehensive",
        "city": "Tuscaloosa", "state_code": "AL", "latitude": 33.2, "longitude": -87.5, "phone": "205-555-0100",
        "website_url": "https://jobs.example", "address_line1": "1 Main St", "address_line2": "Suite 2", "zip": "35401",
        "geocode_source": "census_batch", "source_updated_at": date(2026, 9, 18),
    }
    base.update(kw)
    return base


def test_points_lean_and_sourced(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(rows=[_row(), _row(resource_id="ajc:2", phone=None, geocode_source="nominatim")]))
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] is None
    assert body["points"][0] == {
        "resource_id": "ajc:1", "name": "Tuscaloosa Career Center", "resource_type": "american_job_center_comprehensive",
        "city": "Tuscaloosa", "state_code": "AL", "latitude": 33.2, "longitude": -87.5, "phone": "205-555-0100",
        "website_url": "https://jobs.example", "address": "1 Main St, Suite 2, Tuscaloosa, AL 35401",
        "geocode_source": "census_batch",
    }
    src = body["source"]
    assert src["name"].startswith("U.S. Department of Labor") and src["source_updated_at"] == "2026-09-18"
    assert src["osm_geocoded"] == 1 and "OpenStreetMap" in src["geocoding_credit"]


def test_only_placed_centers_are_selected_and_no_rep_data_is_served(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn).json()
    sql, _ = conn.calls[0]
    assert "latitude IS NOT NULL" in sql and "longitude IS NOT NULL" in sql
    assert "rep" not in sql.lower() and "email" not in sql.lower()
    assert set(body["points"][0]) == {
        "resource_id", "name", "resource_type", "city", "state_code", "latitude", "longitude", "phone",
        "website_url", "address", "geocode_source",
    }


def test_state_filter_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn, {"state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1] == ("AL",)
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["points"] == []
