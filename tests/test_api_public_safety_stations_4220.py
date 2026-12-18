"""Fire, EMS and police station routes: server-side clusters and state bounds (#4220). The pool is mocked."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import public_safety_station_points as ps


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ps, "get_db_pool", pool)
    ps._cache.clear()
    app = FastAPI()
    app.include_router(ps.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _cell(n: int, **one):
    base = {"n": n, "lat": 33.2098765, "lon": -87.5691234}
    for k in ("public_safety_station_id", "name", "address", "city", "state_code", "zip", "source_updated_on"):
        base[k] = one.get(k)
    return base


VIEW = {"bbox": "-90,30,-80,36", "zoom": 6, "kind": "fire_ems"}


def test_a_group_is_a_count_and_one_station_is_a_point(monkeypatch):
    conn = _Conn(
        [
            _cell(12),
            _cell(
                1,
                public_safety_station_id="usgs:abc",
                name="Tuscaloosa Fire Station 1",
                address="2325 6th Street",
                city="Tuscaloosa",
                state_code="AL",
                zip="35401",
                source_updated_on=date(2020, 6, 7),
            ),
        ]
    )
    r = _get(monkeypatch, conn, "/api/public-safety/station-clusters", {**VIEW, "state": "al"})
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["total"] == 13 and d["kind"] == "fire_ems"
    assert d["clusters"] == [{"lat": 33.20988, "lon": -87.56912, "count": 12}]
    p = d["points"][0]
    assert p["name"] == "Tuscaloosa Fire Station 1" and p["source_updated_on"] == "2020-06-07"
    assert "phone" not in p  # the source has none, so the API offers none
    assert "USGS" in d["attribution"] or "Geological Survey" in d["attribution"]
    sql, params = conn.calls[0]
    assert "FROM public_safety_station" in sql and "station_kind = $7" in sql
    assert params[5] == "AL" and params[6] == "fire_ems"


def test_police_is_its_own_layer(monkeypatch):
    conn = _Conn([_cell(3)])
    _get(monkeypatch, conn, "/api/public-safety/station-clusters", {**VIEW, "kind": "police"})
    assert conn.calls[0][1][6] == "police"


def test_an_unknown_kind_is_422(monkeypatch):
    r = _get(monkeypatch, _Conn(), "/api/public-safety/station-clusters", {**VIEW, "kind": "hospital"})
    assert r.status_code == 422


def test_the_kind_is_part_of_the_cache_key(monkeypatch):
    conn = _Conn([_cell(3)])

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ps, "get_db_pool", pool)
    ps._cache.clear()
    app = FastAPI()
    app.include_router(ps.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            await c.get("/api/public-safety/station-clusters", params=VIEW)
            await c.get("/api/public-safety/station-clusters", params=VIEW)
            await c.get("/api/public-safety/station-clusters", params={**VIEW, "kind": "police"})

    asyncio.run(go())
    assert [c[1][6] for c in conn.calls] == ["fire_ems", "police"]


def test_not_published_yet_is_unavailable_not_an_error(monkeypatch):
    r = _get(monkeypatch, _Conn(missing=True), "/api/public-safety/station-clusters", VIEW)
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["points"] == []


def test_bad_bbox_is_422(monkeypatch):
    r = _get(monkeypatch, _Conn(), "/api/public-safety/station-clusters", {**VIEW, "bbox": "1,2,3"})
    assert r.status_code == 422


def test_states_give_bounds_for_fitting(monkeypatch):
    rows = [{"state_code": "AL", "stations": 1537, "west": -88.4, "south": 30.2, "east": -85.0, "north": 35.0}]
    conn = _Conn(rows)
    r = _get(monkeypatch, conn, "/api/public-safety/station-states", {"kind": "fire_ems"})
    d = r.json()
    assert d["available"] is True and d["total"] == 1537 and d["kind"] == "fire_ems"
    assert d["states"][0]["state_code"] == "AL" and d["states"][0]["west"] == -88.4
    assert conn.calls[0][1] == ("fire_ems",)
