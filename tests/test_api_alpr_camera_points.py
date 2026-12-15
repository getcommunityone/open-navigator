"""License plate reader camera routes: server-side clusters (#2308) and state counts (#2229)."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import alpr_camera_points as cp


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


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cp, "get_db_pool", pool)
    cp._cache.clear()
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/alpr-cameras/clusters", params=params)

    return asyncio.run(go())


def _cell(n: int, lat: float = 33.2098765, lon: float = -87.5691234, **one):
    return {
        "n": n,
        "lat": lat,
        "lon": lon,
        "id": one.get("id"),
        "brand": one.get("brand"),
        "operator": one.get("operator"),
    }


US = {"bbox": "-125,24,-66,50", "zoom": 4}


def test_clusters_carry_counts_and_a_single_camera_its_tags(monkeypatch) -> None:
    rows = [
        _cell(4219, 29.8, -95.4),
        _cell(
            1,
            id="node/7",
            brand="Flock Safety",
            operator="Tuscaloosa Police Department",
        ),
    ]
    conn = _Conn(rows=rows)
    r = _get(monkeypatch, conn, US)
    assert r.status_code == 200
    b = r.json()
    assert (
        b["available"] is True
        and b["total"] == 4220
        and b["zoom"] == 4
        and b["state_code"] is None
    )
    assert b["clusters"][0] == {
        "lat": 29.8,
        "lon": -95.4,
        "count": 4219,
        "id": None,
        "brand": None,
        "operator": None,
        "facing": None,
        "mount_type": None,
        "place_name": None,
        "county_name": None,
        "state_code": None,
        "last_seen": None,
        "west": None,
        "south": None,
        "east": None,
        "north": None,
    }
    assert b["individual"] is False
    one = b["clusters"][1]
    assert (
        one["id"] == "node/7"
        and one["brand"] == "Flock Safety"
        and one["lat"] == 33.20988
        and one["lon"] == -87.56912
    )
    assert (
        b["attribution"] == "© OpenStreetMap contributors · DeFlock"
        and b["license"] == "ODbL"
    )
    sql, params = conn.calls[0]
    assert "is_listed" in sql and "GROUP BY" in sql
    assert params == (
        -125.0,
        24.0,
        -66.0,
        50.0,
        cp.cell_degrees(4),
        None,
        cp.INDIVIDUAL_MAX,
    )


def test_cell_size_halves_with_each_zoom() -> None:
    assert cp.cell_degrees(0) == 60 * 360 / 256
    assert cp.cell_degrees(5) == cp.cell_degrees(4) / 2
    # Street level: every camera on its own.
    assert cp.cell_degrees(cp.INDIVIDUAL_ZOOM) == 1e-7


def test_state_filter_cache_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_cell(3)])
    body = _get(monkeypatch, conn, {**US, "state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1][5] == "AL"
    r = _get(monkeypatch, _Conn(missing=True), US)
    assert (
        r.status_code == 200
        and r.json()["available"] is False
        and r.json()["clusters"] == []
    )


def test_the_same_view_is_served_from_cache(monkeypatch) -> None:
    conn = _Conn(rows=[_cell(3)])

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cp, "get_db_pool", pool)
    cp._cache.clear()
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            a = await c.get("/api/alpr-cameras/clusters", params=US)
            b = await c.get("/api/alpr-cameras/clusters", params=US)
            return a, b

    a, b = asyncio.run(go())
    assert a.json() == b.json() and len(conn.calls) == 1


def test_bad_bbox_and_zoom_are_rejected(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"bbox": "1,2,3", "zoom": 4}).status_code == 422
    assert (
        _get(monkeypatch, _Conn(), {"bbox": "10,0,5,1", "zoom": 4}).status_code == 422
    )
    assert (
        _get(monkeypatch, _Conn(), {"bbox": "-125,24,-66,50", "zoom": 30}).status_code
        == 422
    )


def _get_states(monkeypatch, conn: _Conn) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/alpr-cameras/states")

    return asyncio.run(go())


def test_state_counts_for_the_national_bubbles(monkeypatch) -> None:
    rows = [
        {
            "state_code": "CA",
            "state": "California",
            "cameras": 22010,
            "latitude": 35.123456,
            "longitude": -119.98765,
            "west": -124.2,
            "south": 32.5,
            "east": -114.13,
            "north": 41.99,
        },
        {
            "state_code": "TX",
            "state": "Texas",
            "cameras": 17643,
            "latitude": 31.0,
            "longitude": -97.5,
            "west": -106.6,
            "south": 25.9,
            "east": -93.5,
            "north": 36.5,
        },
    ]
    b = _get_states(monkeypatch, _Conn(rows=rows)).json()
    assert b["available"] is True and b["total"] == 39653
    assert b["states"][0] == {
        "state_code": "CA",
        "state": "California",
        "cameras": 22010,
        "latitude": 35.1235,
        "longitude": -119.9877,
        "west": -124.2,
        "south": 32.5,
        "east": -114.13,
        "north": 41.99,
    }
    r = _get_states(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False


def test_a_single_camera_carries_its_facing_and_details_2954(monkeypatch) -> None:
    one = _cell(1, id="node/9", brand="Flock Safety")
    one.update(
        facing=[90, 270],
        mount_type="pole",
        place_name="Tuscaloosa",
        county_name="Tuscaloosa County",
        state_code="AL",
        last_seen="2026-12-09",
    )
    # a cell of many cameras never carries one camera's facing, even if the row had one
    many = _cell(3)
    many.update(facing=[10])
    r = _get(
        monkeypatch, _Conn(rows=[one, many]), {"bbox": "-88,33,-87,34", "zoom": 18}
    )
    a, b = r.json()["clusters"]
    assert a["facing"] == [90, 270] and a["mount_type"] == "pole"
    assert (a["place_name"], a["county_name"], a["state_code"], a["last_seen"]) == (
        "Tuscaloosa",
        "Tuscaloosa County",
        "AL",
        "2026-12-09",
    )
    assert b["facing"] is None and b["count"] == 3


def test_an_unmapped_direction_stays_null_2954(monkeypatch) -> None:
    one = _cell(1, id="node/10")
    one.update(facing=None)
    r = _get(monkeypatch, _Conn(rows=[one]), {"bbox": "-88,33,-87,34", "zoom": 18})
    assert r.json()["clusters"][0]["facing"] is None


def test_few_cameras_come_back_one_by_one_and_a_group_carries_its_bounds(monkeypatch) -> None:
    """#3492: a box of INDIVIDUAL_MAX cameras or fewer is street level at any zoom; a group's bounds let a click fit it."""
    few = [
        {**_cell(1, id="node/7"), "cell": 1e-7},
        {**_cell(2), "cell": 1e-7, "west": -87.57, "south": 33.2, "east": -87.56, "north": 33.21},
    ]
    b = _get(monkeypatch, _Conn(rows=few), {"bbox": "-88,33,-87,34", "zoom": 10}).json()
    assert b["individual"] is True
    assert b["clusters"][0]["west"] is None
    assert (b["clusters"][1]["west"], b["clusters"][1]["north"]) == (-87.57, 33.21)
    many = [{**_cell(600), "cell": cp.cell_degrees(10)}]
    assert _get(monkeypatch, _Conn(rows=many), {"bbox": "-88,33,-87,34", "zoom": 10}).json()["individual"] is False
    assert "<= $7" in cp._CLUSTERS_SQL


def _get_counties(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/alpr-cameras/counties", params=params)

    return asyncio.run(go())


def test_counties_give_each_county_its_count_centre_and_bounds(monkeypatch) -> None:
    """#3492: the state map's high-level view, one bubble a county."""
    row = {
        "county_geoid": "01073",
        "county_name": "Jefferson County",
        "cameras": 797,
        "latitude": 33.51,
        "longitude": -86.8,
        "west": -87.2,
        "south": 33.2,
        "east": -86.5,
        "north": 33.8,
    }
    conn = _Conn(rows=[row])
    b = _get_counties(monkeypatch, conn, {"state": "al"}).json()
    assert b["available"] is True and b["state_code"] == "AL" and b["total"] == 797
    assert b["counties"][0]["county_name"] == "Jefferson County" and b["counties"][0]["west"] == -87.2
    assert conn.calls[0][1] == ("AL",)
    assert _get_counties(monkeypatch, _Conn(missing=True), {"state": "AL"}).json()["available"] is False
    assert _get_counties(monkeypatch, _Conn(), {}).status_code == 422


def test_the_response_names_its_street_level_zoom() -> None:
    """#2413: the camera map reads the street-level zoom from the API instead of keeping its own copy."""
    out = cp.build_clusters([], "AL", 5)
    assert out.individual_zoom == cp.INDIVIDUAL_ZOOM == 17
    assert cp.CameraClusters().individual_zoom == cp.INDIVIDUAL_ZOOM
