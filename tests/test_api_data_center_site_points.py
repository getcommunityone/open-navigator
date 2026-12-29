"""GET /api/data-centers/site-points (#2233): every mapped data center site, lean, for the map's locations layer."""
from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import data_center_site_points as sp


class _Conn:
    def __init__(
        self,
        rows=None,
        missing=False,
        cols=(),
        *,
        footprint_rows=None,
        structure_missing=False,
        footprint_missing=False,
        has_footprint=True,
    ):
        self.cols = cols
        self.rows = rows or []
        self.footprint_rows = footprint_rows or []
        self.missing = missing
        self.structure_missing = structure_missing or missing
        self.footprint_missing = footprint_missing or missing
        self.has_footprint = has_footprint
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "pg_attribute" in sql:
            return [{"attname": c} for c in self.cols]
        self.calls.append((sql, params))
        if "FROM data_center_site_footprint" in sql and "EXISTS" not in sql:
            if self.footprint_missing:
                raise asyncpg.exceptions.UndefinedTableError("missing footprint")
            return self.footprint_rows
        if "FROM data_center_site_structure" in sql and "EXISTS" not in sql:
            if self.structure_missing:
                raise asyncpg.exceptions.UndefinedTableError("missing structure")
            return self.rows
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        if "data_center_site_footprint" in sql:
            return self.has_footprint
        return True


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


@pytest.fixture(autouse=True)
def _fresh_schema_cache():
    sp._schema_cache.update(at=0.0, cols=frozenset(), structure=False, footprint=False)


def _get(monkeypatch, conn: _Conn, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(sp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(sp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/data-centers/site-points", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "data_center_site_id": "s1", "site_name": "Delta Forge 2", "status": "planned", "latitude": 33.2,
        "longitude": -87.3, "operator": "Applied Digital", "state_code": "AL", "source_name": "Epoch AI",
        "license": "CC BY 4.0", "city": "Brookwood", "address": None,
        "source_url": "https://suedatacenters.org/data-centers/x",
        "county": "Tuscaloosa County", "status_as_of": date(2026, 10, 30), "capacity_mw_planned": 120.0,
        "capacity_mw_operational": None, "source_count": 2, "coordinate_precision": "approximate", "has_structure": True,
        "address_approximate": None, "address_source": None,
    }
    base.update(kw)
    return base


def test_national_points_lean_and_sourced(monkeypatch) -> None:
    conn = _Conn(cols=sp._NEW_COLUMNS, rows=[_row(), _row(data_center_site_id="s2", status="operating", source_name="US Data Center Registry (SueDataCenters.org)")])
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["total"] == 2 and body["state_code"] is None
    assert body["items"][0] == {
        "id": "s1", "name": "Delta Forge 2", "status": "planned", "latitude": 33.2, "longitude": -87.3,
        "operator": "Applied Digital", "state_code": "AL", "source_name": "Epoch AI", "license": "CC BY 4.0",
        # The street map's pin popup (#2279): the place, the address when the source has one, and the source page.
        "city": "Brookwood", "address": None, "source_url": "https://suedatacenters.org/data-centers/x",
        # The site card (#2663): what the record knows, null where it doesn't say.
        "county": "Tuscaloosa County", "status_as_of": "2026-10-30", "capacity_mw_planned": 120.0,
        "capacity_mw_operational": None, "source_count": 2, "coordinate_precision": "approximate", "has_structure": True,
        # #3482: whether the address was looked up from the point, and where from; null with no address.
        "address_approximate": None, "address_source": None,
    }
    sql, params = conn.calls[0]
    assert params == (None,)
    # Only drawable sites: a live status and coordinates.
    assert "latitude IS NOT NULL" in sql and "'cancelled'" not in sql and "status IN" in sql


def test_state_filter_and_unpublished(monkeypatch) -> None:
    conn = _Conn(rows=[_row()])
    body = _get(monkeypatch, conn, {"state": "al"}).json()
    assert body["state_code"] == "AL" and conn.calls[0][1] == ("AL",)
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200 and r.json()["available"] is False and r.json()["items"] == []


def test_new_columns_not_published_yet_select_null(monkeypatch) -> None:
    conn = _Conn(rows=[_row(source_count=None, coordinate_precision=None)], cols=())
    body = _get(monkeypatch, conn).json()
    assert body["available"] is True and body["items"][0]["source_count"] is None
    sql = conn.calls[0][0]
    assert "NULL AS source_count" in sql and "NULL AS coordinate_precision" in sql and "s.source_count" not in sql
    assert "data_center_site_structure" in sql


def test_sql_selects_new_columns_when_present() -> None:
    sql = sp._points_sql(frozenset(sp._NEW_COLUMNS), True)
    assert "s.source_count" in sql and "s.coordinate_precision" in sql and "has_structure" in sql
    assert "FALSE AS has_structure" in sp._points_sql(frozenset(), False)


_SQUARE = {"type": "Polygon", "coordinates": [[[-122.3, 47.5], [-122.3, 47.6], [-122.2, 47.6], [-122.3, 47.5]]]}


def _structure(monkeypatch, conn: _Conn, site_id: str = "s1") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(sp, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(sp.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/data-centers/sites/{site_id}/structure")

    return asyncio.run(go())


def test_structure_returns_outline(monkeypatch) -> None:
    row = {
        "data_center_site_id": "s1", "match_method": "contains_point", "distance_m": 0.0, "square_feet": 74557.0,
        "height_m": 12.5, "image_date": date(2023, 5, 1), "footprint_geojson": json.dumps(_SQUARE),
        "source_url": "https://example.org/usa-structures", "license": "CC BY 4.0",
        "attribution": "USA Structures: Oak Ridge National Laboratory and FEMA Geospatial Response Office",
    }
    conn = _Conn(rows=[row])
    r = _structure(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["footprint"] == _SQUARE and body["match_method"] == "contains_point" and body["image_date"] == "2023-05-01"
    assert body["square_feet"] == 74557.0 and body["license"] == "CC BY 4.0"
    assert conn.calls[0][1] == ("s1",)


def test_structure_404_without_a_match_or_table(monkeypatch) -> None:
    assert _structure(monkeypatch, _Conn(rows=[])).status_code == 404
    assert _structure(monkeypatch, _Conn(missing=True)).status_code == 404


def test_a_looked_up_address_is_marked_approximate_with_its_source(monkeypatch) -> None:
    """#3482: the street map popup and the site card say "Near ..." and credit OpenStreetMap from these."""
    row = _row(address="Industrial Avenue, Janesville", address_approximate=True, address_source="nominatim_reverse")
    item = _get(monkeypatch, _Conn(cols=sp._NEW_COLUMNS, rows=[row])).json()["items"][0]
    assert item["address"] == "Industrial Avenue, Janesville"
    assert item["address_approximate"] is True and item["address_source"] == "nominatim_reverse"


def test_points_sql_checks_footprint_fallback() -> None:
    both = sp._points_sql(frozenset(), True, True)
    assert "data_center_site_structure" in both and "data_center_site_footprint" in both and " OR " in both
    osm_only = sp._points_sql(frozenset(), False, True)
    assert "data_center_site_structure" not in osm_only and "data_center_site_footprint" in osm_only
    assert "FALSE AS has_structure" in sp._points_sql(frozenset(), False, False)


def test_structure_falls_back_to_osm_footprint(monkeypatch) -> None:
    """#2642: serve OSM data_center_site_footprint when USA Structures has no match or isn't published."""
    osm_row = {
        "data_center_site_id": "s1",
        "match_method": "nearest",
        "distance_m": 42.5,
        "square_feet": None,
        "height_m": None,
        "image_date": None,
        "footprint_geojson": json.dumps(_SQUARE),
        "source_url": "https://www.openstreetmap.org/way/123",
        "license": "ODbL",
        "attribution": "© OpenStreetMap contributors",
    }
    for conn in (
        _Conn(rows=[], footprint_rows=[osm_row]),
        _Conn(structure_missing=True, footprint_missing=False, footprint_rows=[osm_row]),
    ):
        r = _structure(monkeypatch, conn)
        assert r.status_code == 200
        body = r.json()
        assert body["footprint"] == _SQUARE
        assert body["match_method"] == "nearest"
        assert body["distance_m"] == 42.5
        assert body["square_feet"] is None and body["height_m"] is None and body["image_date"] is None
        assert body["license"] == "ODbL"
        assert body["attribution"] == "© OpenStreetMap contributors"
        assert body["source_url"] == "https://www.openstreetmap.org/way/123"


def test_structure_prefers_usa_structures_over_osm(monkeypatch) -> None:
    usa_row = {
        "data_center_site_id": "s1",
        "match_method": "contains_point",
        "distance_m": 0.0,
        "square_feet": 74557.0,
        "height_m": 12.5,
        "image_date": date(2023, 5, 1),
        "footprint_geojson": json.dumps(_SQUARE),
        "source_url": "https://example.org/usa-structures",
        "license": "CC BY 4.0",
        "attribution": "USA Structures: Oak Ridge National Laboratory and FEMA Geospatial Response Office",
    }
    osm_row = {
        **usa_row,
        "match_method": "nearest",
        "distance_m": 55.0,
        "license": "ODbL",
        "attribution": "© OpenStreetMap contributors",
    }
    conn = _Conn(rows=[usa_row], footprint_rows=[osm_row])
    r = _structure(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["license"] == "CC BY 4.0" and body["match_method"] == "contains_point"
    assert len(conn.calls) == 1
