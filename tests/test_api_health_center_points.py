"""Health center routes: server-side clusters and state bounds (#2960). The pool is mocked."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import health_center_points as hc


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


def _get(
    monkeypatch, conn: _Conn, path: str, params: dict | None = None
) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(hc, "get_db_pool", pool)
    hc._cache.clear()
    app = FastAPI()
    app.include_router(hc.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _cell(n: int, **one):
    base = {"n": n, "lat": 33.2098765, "lon": -87.5691234}
    for k in (
        "resource_id",
        "name",
        "address",
        "city",
        "state_code",
        "zip",
        "phone",
        "website_url",
    ):
        base[k] = one.get(k)
    return base


BBOX = {"bbox": "-90,30,-80,36", "zoom": 6}


def test_a_group_is_a_count_and_one_site_is_a_point(monkeypatch):
    conn = _Conn(
        [
            _cell(12),
            _cell(
                1,
                resource_id="hrsa:BPS-1",
                name="Tres Puentes",
                address="271 E 138th St",
                city="Bronx",
                state_code="NY",
                zip="10454",
                phone="347-407-7120",
                website_url=None,
            ),
        ]
    )
    r = _get(monkeypatch, conn, "/api/health/center-clusters", {**BBOX, "state": "al"})
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["total"] == 13
    assert d["clusters"] == [{"lat": 33.20988, "lon": -87.56912, "count": 12}]
    assert d["points"][0]["name"] == "Tres Puentes"
    assert d["points"][0]["phone"] == "347-407-7120"
    assert (
        d["points"][0]["website_url"] is None
    )  # as the source has it; nothing is filled in
    assert "HRSA" in d["attribution"] and d["source_url"].startswith(
        "https://data.hrsa.gov"
    )
    sql, params = conn.calls[0]
    assert "resource_type = 'health_center'" in sql and "NOT location_withheld" in sql
    assert params[5] == "AL"


def test_street_level_cells_are_tiny_and_far_zoom_cells_are_wide():
    assert hc._cell(14) < 1e-6
    assert hc._cell(4) > hc._cell(8) > 0


def test_a_second_call_for_the_same_view_is_served_from_cache(monkeypatch):
    conn = _Conn([_cell(3)])
    _get(monkeypatch, conn, "/api/health/center-clusters", BBOX)
    assert len(conn.calls) == 1


def test_not_published_yet_is_unavailable_not_an_error(monkeypatch):
    r = _get(monkeypatch, _Conn(missing=True), "/api/health/center-clusters", BBOX)
    assert (
        r.status_code == 200
        and r.json()["available"] is False
        and r.json()["points"] == []
    )


def test_bad_bbox_is_422(monkeypatch):
    assert (
        _get(
            monkeypatch,
            _Conn(),
            "/api/health/center-clusters",
            {"bbox": "1,2,3", "zoom": 5},
        ).status_code
        == 422
    )


def test_states_give_bounds_for_fitting(monkeypatch):
    rows = [
        {
            "state_code": "AL",
            "centers": 190,
            "west": -88.4,
            "south": 30.2,
            "east": -85.0,
            "north": 35.0,
        }
    ]
    r = _get(monkeypatch, _Conn(rows), "/api/health/center-states")
    d = r.json()
    assert d["available"] is True and d["total"] == 190
    assert d["states"][0]["state_code"] == "AL" and d["states"][0]["west"] == -88.4
