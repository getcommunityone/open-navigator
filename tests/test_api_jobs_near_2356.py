"""GET /api/jobs (#2356): American Job Centers near a place or in a state, each with its source and date."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import jobs_near as jn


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

    monkeypatch.setattr(jn, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(jn.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/jobs", params=params)

    return asyncio.run(go())


def _center(**kw) -> dict[str, Any]:
    base = {
        "resource_id": "ajc:1", "name": "Tuscaloosa Career Center", "resource_type": "american_job_center_comprehensive",
        "address_line1": "1 Main St", "address_line2": None, "city": "Tuscaloosa", "state_code": "AL", "zip": "35401",
        "phone": "205-555-0100", "website_url": "https://jobs.example", "source_updated_at": date(2026, 9, 18),
        "distance_miles": 3.14159,
    }
    base.update(kw)
    return base


def _place_row(**kw) -> dict[str, Any]:
    row = {"place_name": "Tuscaloosa", "place_state_code": "AL", "place_lat": 33.2, **_center()}
    row.update(kw)
    return row


def test_nearest_centers_for_a_place_with_source_and_date(monkeypatch) -> None:
    conn = _Conn(rows=[_place_row(), _place_row(resource_id="ajc:2", name="Northport Center", distance_miles=8.0)])
    r = _get(monkeypatch, conn, {"jurisdiction_id": "city_0177256"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["empty_reason"] is None
    assert body["place_name"] == "Tuscaloosa" and body["state_code"] == "AL" and body["radius_miles"] == 50
    first = body["jobs"][0]
    assert first["distance_miles"] == 3.1 and first["address"] == "1 Main St, Tuscaloosa, AL 35401"
    assert first["source"].startswith("U.S. Department of Labor") and first["source_updated_at"] == "2026-09-18"
    sql, params = conn.calls[0]
    assert "FROM jurisdictions" in sql and "FROM job_resource" in sql and "ORDER BY distance_miles" in sql
    assert params == ("city_0177256", 50.0, 10)


def test_place_with_no_center_nearby_says_so(monkeypatch) -> None:
    empty = {k: None for k in _center()}
    r = _get(monkeypatch, _Conn(rows=[_place_row(**empty)]), {"jurisdiction_id": "town_x", "radius_miles": 25})
    body = r.json()
    assert r.status_code == 200 and body["jobs"] == [] and body["total"] == 0
    assert body["empty_reason"] == "No American Job Center within 25 miles in our data."


def test_place_with_no_location_says_so(monkeypatch) -> None:
    empty = {k: None for k in _center()}
    r = _get(monkeypatch, _Conn(rows=[_place_row(place_lat=None, **empty)]), {"jurisdiction_id": "town_x"})
    assert r.json()["jobs"] == [] and "location" in r.json()["empty_reason"]


def test_unknown_place_is_404(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(rows=[]), {"jurisdiction_id": "nope"}).status_code == 404


def test_state_lists_its_centers_without_distance(monkeypatch) -> None:
    conn = _Conn(rows=[{**_center(distance_miles=None), "total": 41}])
    r = _get(monkeypatch, conn, {"state": "al", "limit": 5})
    body = r.json()
    assert body["state_code"] == "AL" and body["total"] == 41 and body["jobs"][0]["distance_miles"] is None
    assert conn.calls[0][1] == ("AL", 5)


def test_empty_state_never_invents_a_row(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(rows=[]), {"state": "WY"}).json()
    assert body["jobs"] == [] and body["total"] == 0 and body["empty_reason"]


def test_needs_a_place_or_state(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {}).status_code == 400
    assert _get(monkeypatch, _Conn(), {"state": "Alabama"}).status_code == 400
    assert _get(monkeypatch, _Conn(), {"state": "AL", "limit": 500}).status_code == 422


def test_unpublished_relation_is_unavailable_not_an_error(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(missing=True), {"state": "AL"}).json()
    assert body["available"] is False and body["jobs"] == []


def test_job_claim_is_never_read(monkeypatch) -> None:
    assert "job_claim" not in jn.PLACE_SQL and "job_claim" not in jn.STATE_SQL
