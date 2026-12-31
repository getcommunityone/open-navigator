"""Deadly crash routes: server-side clusters and state counts (#4022). The pool is mocked."""

from __future__ import annotations

import asyncio
import re
import sqlite3
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import deadly_crash_points as dc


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

    monkeypatch.setattr(dc, "get_db_pool", pool)
    dc._cache.clear()
    app = FastAPI()
    app.include_router(dc.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _cell(n: int, **one):
    return {
        "n": n,
        "lat": 33.6098765,
        "lon": -84.3691234,
        "fatal_crash_id": "2024-130001",
        "crash_year": 2024,
        "crash_month": 3,
        "deaths": 2,
        "involved_nonmotorist": True,
        "road_name": "SR-85",
        "city_name": "FOREST PARK",
        "county_name": "Clayton County",
        "state_code": "GA",
        **one,
    }


BBOX = {"bbox": "-90,30,-80,36", "zoom": 6}
CLUSTERS = "/api/traffic-safety/crash-clusters"
STATES = "/api/traffic-safety/crash-states"


def test_a_group_is_a_count_and_one_crash_is_a_point(monkeypatch):
    conn = _Conn([_cell(12), _cell(1)])
    r = _get(monkeypatch, conn, CLUSTERS, {**BBOX, "state": "ga"})
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["total"] == 13
    assert d["clusters"] == [{"lat": 33.60988, "lon": -84.36912, "count": 12}]
    p = d["points"][0]
    assert p["year"] == "2024" and p["month"] == 3 and p["deaths"] == 2
    assert p["road_name"] == "SR-85" and p["involved_nonmotorist"] is True
    assert "NHTSA" in d["attribution"] and d["source_url"] == dc.SOURCE_URL
    assert conn.calls[0][1][5] == "GA"


def test_a_point_says_nothing_about_who_or_the_exact_time():
    """AGENTS.md, privacy: only these fields are ever served for one crash."""
    assert set(dc.CrashPoint.model_fields) == {
        "fatal_crash_id",
        "year",
        "month",
        "deaths",
        "involved_nonmotorist",
        "road_name",
        "city_name",
        "county_name",
        "state_code",
        "lat",
        "lon",
    }


def test_a_missing_value_stays_missing(monkeypatch):
    row = _cell(
        1, road_name=None, city_name=None, crash_month=None, involved_nonmotorist=None
    )
    p = _get(monkeypatch, _Conn([row]), CLUSTERS, BBOX).json()["points"][0]
    assert p["road_name"] is None and p["city_name"] is None
    assert p["month"] is None and p["involved_nonmotorist"] is None


def test_street_level_cells_are_tiny_and_far_zoom_cells_are_wide():
    assert dc._cell(14) < 1e-6
    assert dc._cell(4) > dc._cell(8) > 0


def test_not_published_yet_is_unavailable_not_an_error(monkeypatch):
    for path, params in ((CLUSTERS, BBOX), (STATES, None)):
        r = _get(monkeypatch, _Conn(missing=True), path, params)
        assert r.status_code == 200 and r.json()["available"] is False


def test_bad_bbox_is_422(monkeypatch):
    r = _get(monkeypatch, _Conn(), CLUSTERS, {"bbox": "1,2,3", "zoom": 5})
    assert r.status_code == 422


def _state(code, crashes, deaths, provisional):
    return {
        "state_code": code,
        "crashes": crashes,
        "deaths": deaths,
        "west": -85.6,
        "south": 30.4,
        "east": -80.8,
        "north": 35.0,
        "first_year": 2020,
        "last_year": 2024,
        "provisional_year": provisional,
    }


def test_states_give_counts_years_and_bounds(monkeypatch):
    conn = _Conn([_state("GA", 30, 33, 2024), _state("AL", 10, 11, 2024)])
    d = _get(monkeypatch, conn, STATES).json()
    assert d["available"] is True and d["crashes"] == 40 and d["deaths"] == 44
    assert (d["first_year"], d["last_year"], d["provisional_year"]) == (
        "2020",
        "2024",
        "2024",
    )
    assert d["states"][0]["state_code"] == "GA" and d["states"][0]["west"] == -85.6


def test_no_year_is_called_provisional_when_all_are_final(monkeypatch):
    d = _get(monkeypatch, _Conn([_state("GA", 30, 33, None)]), STATES).json()
    assert d["provisional_year"] is None


STREETS = "/api/traffic-safety/streets"


def _street(road, year=2024, deaths=1, **more):
    return {
        "first_year": 2020,
        "last_year": 2024,
        "provisional_year": 2024,
        "road_name": road,
        "crash_year": year,
        "crash_month": 3,
        "deaths": deaths,
        "involved_nonmotorist": False,
        **more,
    }


def test_a_town_s_crashes_are_grouped_by_road_and_add_up(monkeypatch):
    conn = _Conn(
        [
            _street("SR-85", 2024, 2),
            _street("Main St", 2023),
            _street("SR-85", 2021),
            _street(None, 2020),
        ]
    )
    d = _get(
        monkeypatch, conn, STREETS, {"state": "ga", "city": " Forest Park "}
    ).json()
    assert conn.calls[0][1] == ("GA", "Forest Park")
    assert (d["crashes"], d["deaths"], d["unnamed_crashes"]) == (4, 5, 1)
    assert [(r["road_name"], r["crashes"], r["deaths"]) for r in d["roads"]] == [
        ("SR-85", 2, 3),
        ("Main St", 1, 1),
    ]
    assert d["crashes"] == sum(r["crashes"] for r in d["roads"]) + d["unnamed_crashes"]
    assert d["first_year"] == "2020" and d["provisional_year"] == "2024"


def test_a_town_s_crashes_are_the_ones_my_block_counts():
    # Both count by the area nearby_place gives a crash, so a town has one number (#5869).
    from api.routes import my_block

    sql = " ".join(dc._STREETS_SQL.split())
    for column in ("jurisdiction_id", "town_jurisdiction_id"):
        assert f"n.{column} = (SELECT jurisdiction_id FROM place)" in sql
        assert f"x.{column}" in my_block._WHERE["place"]
    assert "WHERE NOT EXISTS (SELECT 1 FROM place)" in sql  # the written name only when no one place of ours has it


def test_a_town_with_no_crash_still_says_the_years(monkeypatch):
    row = _street(None, None, None)
    d = _get(monkeypatch, _Conn([row]), STREETS, {"state": "GA", "city": "X"}).json()
    assert d["available"] is True and d["crashes"] == 0 and d["roads"] == []
    assert d["last_year"] == "2024"


def test_a_street_crash_says_nothing_about_who_or_the_exact_time():
    assert set(dc.StreetCrash.model_fields) == {
        "year",
        "month",
        "deaths",
        "involved_nonmotorist",
    }


def test_streets_need_a_place_and_tolerate_a_missing_table(monkeypatch):
    assert _get(monkeypatch, _Conn(), STREETS, {"state": "GA"}).status_code == 422
    r = _get(
        monkeypatch,
        _Conn(missing=True),
        STREETS,
        {"state": "GA", "city": "Forest Park"},
    )
    assert r.status_code == 200 and r.json()["available"] is False


def test_a_town_written_either_way_is_the_same_town():
    """The SQL's own expression, run here with Postgres's word edges (\\m, \\M) read as \\b."""
    db = sqlite3.connect(":memory:")
    db.create_function(
        "regexp_replace",
        4,
        lambda v, pattern, new, _g: re.sub(
            pattern.replace("\\m", "\\b").replace("\\M", "\\b"), new, v
        ),
    )

    def key(name):
        return db.execute(f"SELECT {dc._city_key_sql('?')}", (name,)).fetchone()[0]

    assert key("ST. LOUIS") == key("SAINT LOUIS") == key("St Louis") == "stlouis"
    assert key("FORT WORTH") == key("Ft. Worth")
    assert key("MOUNT VERNON") == key("Mt Vernon")
    assert key("Fortville") == "fortville"  # whole words only
    for side in ("j.name", "f.city_name", "$2::text"):
        assert dc._city_key_sql(side) in dc._STREETS_SQL
