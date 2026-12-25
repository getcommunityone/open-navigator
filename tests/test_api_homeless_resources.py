"""GET /api/homeless-resources (#2289): help near a place, from public.homeless_resource."""

from __future__ import annotations

import asyncio
import datetime as dt
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import homeless_resources as hr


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


def _get(monkeypatch, conn: _Conn, params: dict | list | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(hr, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(hr.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/homeless-resources", params=params)

    return asyncio.run(go())


ROW = {
    "resource_id": "hsd:2110",
    "name": "Example Shelter",
    "resource_type": "shelter",
    "service_tags": ["shelter", "women"],
    "address": "1 Main St",
    "city": "Tuscaloosa",
    "state_code": "AL",
    "zip": "35401",
    "phone": "(205) 555-0100",
    "website_url": "https://example.org",
    "latitude": 33.2,
    "longitude": -87.5,
    "location_withheld": False,
    "jurisdiction_id": "j1",
    "source": "homelessshelterdirectory",
    "source_url": "https://www.homelessshelterdirectory.org/shelter/x",
    "attribution": "HomelessShelterDirectory.org",
    "last_updated_at": dt.datetime(2026, 12, 7, tzinfo=dt.UTC),
    "distance_miles": 1.234,
    "total": 1,
}


def test_needs_a_place(monkeypatch):
    assert _get(monkeypatch, _Conn()).status_code == 400


def test_lat_without_lon_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn(), {"lat": 33.2}).status_code == 400


def test_bad_tag_is_rejected(monkeypatch):
    assert (
        _get(monkeypatch, _Conn(), {"state": "AL", "tag": "DROP;"}).status_code == 400
    )


def test_point_search_orders_by_distance_and_rounds(monkeypatch):
    conn = _Conn([ROW])
    r = _get(
        monkeypatch,
        conn,
        [("lat", 33.2), ("lon", -87.5), ("tag", "women"), ("tag", "shelter")],
    )
    body = r.json()
    assert r.status_code == 200 and body["available"] and body["total"] == 1
    item = body["items"][0]
    assert item["distance_miles"] == 1.2
    assert item["as_of"] == "2026-12-07"
    sql, params = conn.calls[0]
    assert "ORDER BY distance_miles" in sql and "service_tags @>" in sql
    assert params[3] == ["shelter", "women"]


def test_jurisdiction_search_matches_city_or_county(monkeypatch):
    conn = _Conn([{**ROW, "distance_miles": None}])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "j1"}).json()
    sql, params = conn.calls[0]
    assert "county_jurisdiction_id" in sql and params[0] == "j1"
    assert body["items"][0]["distance_miles"] is None


def test_nothing_found_points_to_211_never_invents(monkeypatch):
    body = _get(monkeypatch, _Conn([]), {"state": "AL"}).json()
    assert body["available"] and body["items"] == [] and "211" in body["note"]


def test_missing_relation_is_unavailable(monkeypatch):
    body = _get(monkeypatch, _Conn(missing=True), {"state": "AL"}).json()
    assert body["available"] is False and body["items"] == []


def test_coordinates_never_reach_the_trace(monkeypatch):
    seen: dict[str, Any] = {}

    class _Span:
        def set_attribute(self, k, v):
            seen[k] = v

        def record_exception(self, e):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class _Tracer:
        def start_as_current_span(self, name):
            return _Span()

    monkeypatch.setattr(hr, "tracer", _Tracer())
    _get(monkeypatch, _Conn([ROW]), {"lat": 33.2, "lon": -87.5})
    assert all("33.2" not in str(v) and "-87.5" not in str(v) for v in seen.values())


def test_where_inside_is_passed_through(monkeypatch):
    """#2581: the suite or floor the source wrote, as its own field."""
    conn = _Conn([{**ROW, "where_inside": "Suite 201"}])
    item = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()["items"][0]
    assert item["where_inside"] == "Suite 201"
    assert "where_inside" in conn.calls[0][0]


class _OldServedCopy(_Conn):
    """A served table built before #2581: no where_inside column."""

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "NULL::text AS where_inside" not in sql:
            raise asyncpg.exceptions.UndefinedColumnError('column "where_inside" does not exist')
        return self.rows


def test_old_served_copy_without_where_inside_still_serves(monkeypatch):
    conn = _OldServedCopy([ROW])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert body["available"] is True and body["items"][0]["where_inside"] is None
    assert len(conn.calls) == 2


def test_faith_based_label_is_passed_through(monkeypatch):
    """#2319: the organization's faith-based flag and named network, as their own fields; null when unknown."""
    conn = _Conn([{**ROW, "is_faith_based": True, "faith_affiliation": "Catholic Charities"}, ROW])
    items = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()["items"]
    assert items[0]["is_faith_based"] is True and items[0]["faith_affiliation"] == "Catholic Charities"
    assert items[1]["is_faith_based"] is None and items[1]["faith_affiliation"] is None
    # Never ranked by it: the order stays name, resource_id.
    assert "ORDER BY name, resource_id" in conn.calls[0][0]


class _PreFaithServedCopy(_Conn):
    """A served table built before #2319: no is_faith_based or faith_affiliation."""

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        for col, typ in (("is_faith_based", "boolean"), ("faith_affiliation", "text")):
            if f"NULL::{typ} AS {col}" not in sql:
                raise asyncpg.exceptions.UndefinedColumnError(f'column "{col}" does not exist')
        return self.rows


def test_old_served_copy_without_faith_columns_still_serves(monkeypatch):
    conn = _PreFaithServedCopy([ROW])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert body["available"] is True and body["items"][0]["is_faith_based"] is None
    assert len(conn.calls) == 3


def _get_coc(monkeypatch, conn: _Conn, jid: str = "tuscaloosa_0177256") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(hr, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(hr.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/homeless-resources/continuum-of-care", params={"jurisdiction_id": jid})

    return asyncio.run(go())


COC_ROW = {
    "coc_code": "XX-500", "coc_name": "Example CoC", "state_code": "AL", "contact_title": "Coordinator",
    "contact_phone": "(555) 555-0100", "contact_phone_ext": None, "contact_email": None, "contact_year": 2021,
    "contact_source_url": "https://example.gov/contacts", "area_source_url": "https://example.gov/areas",
    "share_of_place": 0.95,
}


def test_continuum_of_care_gives_the_main_one_with_its_year_as_text(monkeypatch):
    conn = _Conn([COC_ROW])
    body = _get_coc(monkeypatch, conn).json()
    assert body["available"] is True
    coc = body["continuum_of_care"]
    assert coc["contact_year"] == "2021" and coc["source_url"] == "https://example.gov/contacts"
    assert not [k for k in coc if "first" in k or "last" in k]  # no staff name
    sql, params = conn.calls[0]
    assert "is_main" in sql and params == ("tuscaloosa_0177256",)


def test_continuum_of_care_without_a_contact_still_names_its_source(monkeypatch):
    row = {**COC_ROW, "contact_phone": None, "contact_year": None, "contact_source_url": None}
    coc = _get_coc(monkeypatch, _Conn([row])).json()["continuum_of_care"]
    assert coc["contact_year"] is None and coc["source_url"] == "https://example.gov/areas"


def test_continuum_of_care_is_unavailable_in_a_gap_or_before_publishing(monkeypatch):
    for conn in (_Conn([]), _Conn(missing=True)):
        r = _get_coc(monkeypatch, conn)
        assert r.status_code == 200 and r.json() == {"available": False, "continuum_of_care": None}


def test_continuum_of_care_rejects_a_bad_id(monkeypatch):
    assert _get_coc(monkeypatch, _Conn([]), "a b;").status_code == 400
