"""Venues and parks layer (#3978): server-side groups by kind, the ODbL credit, unavailable until published."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import entertainment_locations as el


class _Conn:
    def __init__(self, rows=None, missing=False, broken=False):
        self.rows = rows or []
        self.missing = missing
        self.broken = broken
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("db down")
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

    monkeypatch.setattr(el, "get_db_pool", pool)
    el._cache.clear()
    app = FastAPI()
    app.include_router(el.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/entertainment/locations", params=params)

    return asyncio.run(go())


def _row(kind: str, n: int, **one):
    base = {"location_kind": kind, "n": n, "lat": 33.7490123, "lon": -84.3879876}
    for k in ("entertainment_location_id", "name", "town", "state_code", "source_url"):
        base[k] = one.get(k)
    return base


VIEW = {"bbox": "-86,30,-80,35", "zoom": 7}


def test_groups_are_per_kind_and_a_single_place_is_a_point_with_its_card(monkeypatch):
    conn = _Conn(
        [
            _row("park", 40),
            _row("music_venue", 3),
            _row(
                "music_venue",
                1,
                entertainment_location_id="osm:node/1",
                name="Test Amphitheater",
                town="Atlanta",
                state_code="GA",
                source_url="https://www.openstreetmap.org/node/1",
            ),
        ]
    )
    r = _get(monkeypatch, conn, {**VIEW, "state": "ga"})
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["total"] == 44
    assert {(c["location_kind"], c["count"]) for c in d["clusters"]} == {
        ("park", 40),
        ("music_venue", 3),
    }
    p = d["points"][0]
    assert (
        p["name"] == "Test Amphitheater"
        and p["kind_label"] == "Music venue"
        and p["town"] == "Atlanta"
    )
    assert p["source_url"] == "https://www.openstreetmap.org/node/1"
    assert p["meeting_count"] is None  # no venue match: null, never 0 (#4135)
    assert d["attribution"] == "© OpenStreetMap contributors"
    assert d["attribution_url"].startswith("https://www.openstreetmap.org/copyright")
    assert "volunteers" in d["coverage_note"]
    sql, params = conn.calls[0]
    assert "GROUP BY e.location_kind" in sql and "LIMIT 5000" in sql
    assert params[5] == "GA" and params[6] is None


def test_kind_filter_reaches_the_query_and_a_bad_kind_is_refused(monkeypatch):
    conn = _Conn([])
    r = _get(monkeypatch, conn, {**VIEW, "kind": "park"})
    assert r.status_code == 200 and r.json()["kind"] == "park"
    assert conn.calls[0][1][6] == "park"
    assert _get(monkeypatch, _Conn([]), {**VIEW, "kind": "bar"}).status_code == 422


def test_a_non_http_link_and_an_unknown_kind_are_dropped(monkeypatch):
    conn = _Conn(
        [
            _row(
                "park",
                1,
                entertainment_location_id="osm:way/2",
                name="Some Park",
                source_url="javascript:x",
            ),
            _row(
                "theatre", 1, entertainment_location_id="osm:node/3", name="Playhouse"
            ),
        ]
    )
    d = _get(monkeypatch, conn, VIEW).json()
    assert [p["name"] for p in d["points"]] == ["Some Park"]
    assert d["points"][0]["source_url"] is None


def test_bbox_and_zoom_are_required_and_checked(monkeypatch):
    assert _get(monkeypatch, _Conn([]), {"zoom": 5}).status_code == 422
    assert _get(monkeypatch, _Conn([]), {"bbox": "1,2,3", "zoom": 5}).status_code == 422


def test_street_level_cells_are_tiny_and_far_zoom_cells_are_wide():
    assert el._cell(15) < 1e-6
    assert el._cell(4) > el._cell(8) > 0


def test_not_published_yet_is_unavailable_with_the_credit(monkeypatch):
    r = _get(monkeypatch, _Conn(missing=True), VIEW)
    d = r.json()
    assert (
        r.status_code == 200
        and d["available"] is False
        and d["points"] == []
        and d["clusters"] == []
    )
    assert d["attribution"] == "© OpenStreetMap contributors"


def test_a_database_failure_is_a_503(monkeypatch):
    assert _get(monkeypatch, _Conn(broken=True), VIEW).status_code == 503


def _states(monkeypatch, conn: _Conn) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(el, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(el.router, prefix="/api")

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.get("/api/entertainment/location-states")

    return asyncio.run(go())


def test_location_states_counts_each_kind_and_carries_the_credit(monkeypatch):
    row = {
        "state_code": "ZZ",
        "total": 12,
        "music_venues": 2,
        "arenas_or_stadiums": 3,
        "parks": 7,
    }
    body = _states(monkeypatch, _Conn([row])).json()
    assert body["available"] is True
    assert body["states"] == [row]
    assert body["attribution"] == "© OpenStreetMap contributors"
    assert "volunteers" in body["coverage_note"]


def test_location_states_before_publish_and_on_failure(monkeypatch):
    missing = _states(monkeypatch, _Conn(missing=True))
    assert missing.status_code == 200
    assert missing.json()["available"] is False
    assert missing.json()["states"] == []
    assert _states(monkeypatch, _Conn(broken=True)).status_code == 503
