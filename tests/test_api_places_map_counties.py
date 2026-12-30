"""One state's mapped places by county (#5638). The pool is mocked."""

from __future__ import annotations

import asyncio

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import places_map_counties as pc

PATH = "/api/places-map/counties"
ROWS = [
    {
        "id": "jefferson_01073",
        "n": 7,
        "county_geoid": "01073",
        "name": "Jefferson County",
    },
    {"id": None, "n": 2, "county_geoid": None, "name": None},
    {
        "id": "bibb_01007",
        "n": 1,
        "county_geoid": "01007",
        "name": "Bibb County",
    },
]


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None):
        self.rows, self.error, self.calls = rows or [], error, []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return self

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


def _get(monkeypatch, conn: _Conn, clear: bool = True, **params) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(pc, "get_db_pool", pool)
    if clear:
        pc._cache.clear()
    app = FastAPI()
    app.include_router(pc.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(PATH, params=params)

    return asyncio.run(go())


def test_the_counties_and_the_rest_add_up_to_the_total(monkeypatch):
    conn = _Conn(ROWS)
    d = _get(monkeypatch, conn, layer="cameras", state="al").json()
    assert d["available"] is True and d["state_code"] == "AL"
    assert [(c["county_geoid"], c["places"]) for c in d["counties"]] == [
        ("01073", 7),
        ("01007", 1),
    ]
    assert d["no_county"] == 2
    assert d["total"] == sum(c["places"] for c in d["counties"]) + d["no_county"] == 10
    assert conn.calls[0][1] == ("AL",)


@pytest.mark.parametrize(
    ("layer", "relation", "listed_only"),
    [
        ("cameras", "alpr_camera", True),
        ("crashes", "fatal_crash", False),
        ("venues", "entertainment_location", False),
    ],
)
def test_each_layer_counts_the_rows_its_map_counts(
    monkeypatch, layer, relation, listed_only
):
    """Only the camera map leaves rows out (`is_listed`), so only its counties do."""
    conn = _Conn(ROWS)
    _get(monkeypatch, conn, layer=layer, state="AL")
    sql = conn.calls[0][0]
    assert f"FROM {relation} p" in sql and "p.state_code = $1" in sql
    assert ("is_listed" in sql) is listed_only


def test_a_second_ask_is_answered_from_memory(monkeypatch):
    first, second = _Conn(ROWS), _Conn([])
    _get(monkeypatch, first, layer="venues", state="AL")
    d = _get(monkeypatch, second, clear=False, layer="venues", state="AL").json()
    assert d["total"] == 10 and not second.calls


def test_not_published_yet_is_unavailable_not_an_error(monkeypatch):
    err = asyncpg.exceptions.UndefinedTableError("missing")
    r = _get(monkeypatch, _Conn(error=err), layer="crashes", state="AL")
    assert r.status_code == 200
    assert r.json()["available"] is False and r.json()["counties"] == []


def test_a_failed_read_is_a_503_and_bad_input_a_422(monkeypatch):
    r = _get(monkeypatch, _Conn(error=OSError("down")), layer="crashes", state="AL")
    assert r.status_code == 503
    for bad in ({"layer": "health", "state": "AL"}, {"layer": "cameras"}):
        assert _get(monkeypatch, _Conn(ROWS), **bad).status_code == 422


def test_the_route_is_served_by_both_apps():
    for path in ("api/app.py", "api/main.py"):
        with open(path, encoding="utf-8") as f:
            assert "places_map_counties_routes.router" in f.read(), path
