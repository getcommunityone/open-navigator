"""Synthetic unit tests for private shelter location withholding (#5272).

All fixtures are synthetic — no real shelter names, cities, or addresses appear here.
"""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import homeless_resources as hr


class _Conn:
    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.rows


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, path: str, conn: _Conn, params: dict | list | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(hr, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(hr.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _row(**overrides: Any) -> dict[str, Any]:
    base = {
        "resource_id": "hsd:1",
        "name": "Example Shelter",
        "resource_type": "shelter",
        "service_tags": ["shelter"],
        "address": "100 Example Way",
        "where_inside": "Suite 1",
        "city": "Sampletown",
        "state_code": "ZZ",
        "zip": "00001",
        "phone": "(555) 010-0001",
        "website_url": "https://example.org",
        "latitude": 35.0,
        "longitude": -90.0,
        "location_withheld": False,
        "jurisdiction_id": "sampletown_9900001",
        "source": "homelessshelterdirectory",
        "source_url": "https://example.org/listing",
        "attribution": "Example Source",
        "last_updated_at": dt.datetime(2026, 12, 1, tzinfo=dt.UTC),
        "distance_miles": None,
        "total": 1,
    }
    base.update(overrides)
    return base


def test_cross_source_withholding_propagates_by_normalized_key(monkeypatch):
    flagged = _row(
        resource_id="hsd:10",
        name="Harbor Hope Center",
        address=None,
        where_inside=None,
        latitude=None,
        longitude=None,
        location_withheld=True,
        total=2,
    )
    unflagged_dup = _row(
        resource_id="feedam:99",
        source="feedam",
        name="Harbor, Hope Center!",
        city=" sampletown ",
        state_code="zz",
        address="200 Secret Ave",
        where_inside="Apt 2",
        latitude=35.01,
        longitude=-90.01,
        location_withheld=False,
        total=2,
    )
    body = _get(monkeypatch, "/api/homeless-resources", _Conn([flagged, unflagged_dup]), {"state": "ZZ"}).json()
    assert len(body["items"]) == 2
    for item in body["items"]:
        assert item["location_withheld"] is True
        assert item["address"] is None
        assert item["where_inside"] is None
        assert item["latitude"] is None
        assert item["longitude"] is None
        assert item["distance_miles"] is None


def test_expanded_private_shelter_patterns_and_non_matches():
    for name in (
        "Northside Safe House",
        "Riverview Battered Women's Shelter",
        "Family Violence Crisis Center",
        "Sexual Assault Survivors Shelter",
        "Human Trafficking Recovery Home",
        "Safe Haven Transitional Shelter",
    ):
        assert hr.is_private_shelter_text(name) is True, name

    for name in (
        "Community Food Pantry",
        "Downtown Men's Emergency Shelter",
        "Metro Health Center",
        "St. Jude Soup Kitchen",
    ):
        assert hr.is_private_shelter_text(name) is False, name


def test_radius_search_excludes_withheld_and_pattern_matches(monkeypatch):
    conn = _Conn([
        _row(resource_id="hsd:1", name="Community Food Pantry", distance_miles=1.0, total=2),
        _row(resource_id="hsd:2", name="Oak Safe House", distance_miles=0.4, location_withheld=False, total=2),
    ])
    body = _get(monkeypatch, "/api/homeless-resources", conn, {"lat": 35.0, "lon": -90.0}).json()
    sql, _ = conn.calls[0]
    assert "location_withheld IS NOT TRUE" in sql
    assert [i["resource_id"] for i in body["items"]] == ["hsd:1"]
    assert body["total"] == 1


def test_shelter_points_drops_expanded_private_shelter_names(monkeypatch):
    conn = _Conn([
        _row(resource_id="hsd:1", name="Downtown Emergency Shelter"),
        _row(resource_id="hsd:2", name="Maple Safe House", location_withheld=False),
    ])
    body = _get(monkeypatch, "/api/homeless-resources/shelter-points", conn, {"state": "ZZ"}).json()
    assert [i["id"] for i in body["items"]] == ["hsd:1"]
    assert body["total"] == 1
