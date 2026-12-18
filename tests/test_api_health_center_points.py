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
        if "hospital_ed_time" in sql:  # no ER times unless a test gives them (#3136)
            return []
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
    assert d["clusters"] == [
        {"kind": "health_center", "lat": 33.20988, "lon": -87.56912, "count": 12}
    ]
    assert d["points"][0]["name"] == "Tres Puentes"
    assert d["points"][0]["phone"] == "347-407-7120"
    assert (
        d["points"][0]["website_url"] is None
    )  # as the source has it; nothing is filled in
    assert "HRSA" in d["attribution"] and d["source_url"].startswith(
        "https://data.hrsa.gov"
    )
    sql, params = conn.calls[0]
    assert "FROM care_location" in sql and "kind = ANY" in sql
    assert params[5] == "AL"
    assert params[6] == ["health_center"]  # the default, so today's map is unchanged
    assert d["kinds"] == ["health_center"]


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


# --- Care locations (#3128) ---


class _MissingFirst(_Conn):
    """care_location not published yet: the first statement fails, the health center fallback answers."""

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if len(self.calls) == 1:
            raise asyncpg.exceptions.UndefinedTableError("care_location")
        return self.rows


def test_hospitals_and_health_centers_come_back_with_their_kind(monkeypatch):
    conn = _Conn(
        [
            {**_cell(40), "kind": "hospital"},
            {**_cell(9), "kind": "health_center"},
            {
                **_cell(
                    1,
                    resource_id="hifld:123",
                    name="DCH Regional Medical Center",
                    state_code="AL",
                ),
                "kind": "hospital",
                "source": "hifld",
            },
        ]
    )
    r = _get(
        monkeypatch,
        conn,
        "/api/health/center-clusters",
        {**BBOX, "kinds": "hospital,health_center"},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["kinds"] == [
        "health_center",
        "hospital",
    ]  # legend order, whatever order was asked
    assert d["total"] == 50
    assert [(c["kind"], c["count"]) for c in d["clusters"]] == [
        ("hospital", 40),
        ("health_center", 9),
    ]
    assert d["points"][0]["kind"] == "hospital" and d["points"][0]["source"] == "hifld"
    assert [s["kind"] for s in d["sources"]] == ["health_center", "hospital"]
    assert "HIFLD" in d["attribution"] and "HRSA" in d["attribution"]
    assert conn.calls[0][1][6] == ["health_center", "hospital"]


def test_hospitals_only_names_only_the_hospital_source(monkeypatch):
    conn = _Conn([{**_cell(2), "kind": "hospital"}])
    d = _get(
        monkeypatch, conn, "/api/health/center-clusters", {**BBOX, "kinds": "hospital"}
    ).json()
    assert d["kinds"] == ["hospital"]
    assert [s["kind"] for s in d["sources"]] == ["hospital"]
    assert "HRSA" not in d["attribution"]


def test_an_unknown_kind_is_422(monkeypatch):
    r = _get(
        monkeypatch,
        _Conn(),
        "/api/health/center-clusters",
        {**BBOX, "kinds": "hospital,spa"},
    )
    assert r.status_code == 422


def test_kinds_are_part_of_the_cache_key(monkeypatch):
    conn = _Conn([_cell(3)])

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
            await c.get("/api/health/center-clusters", params=BBOX)
            await c.get(
                "/api/health/center-clusters", params={**BBOX, "kinds": "hospital"}
            )
            await c.get("/api/health/center-clusters", params=BBOX)

    asyncio.run(go())
    assert len(conn.calls) == 2


def test_before_care_location_is_published_health_centers_still_draw(monkeypatch):
    conn = _MissingFirst([_cell(5)])
    d = _get(
        monkeypatch,
        conn,
        "/api/health/center-clusters",
        {**BBOX, "kinds": "health_center,hospital"},
    ).json()
    assert d["available"] is True and d["total"] == 5
    assert d["kinds"] == [
        "health_center"
    ]  # hospitals aren't claimed when they weren't read
    assert (
        "FROM homeless_resource" in conn.calls[1][0]
        and "NOT location_withheld" in conn.calls[1][0]
    )


def test_hospitals_only_before_care_location_is_unavailable(monkeypatch):
    conn = _MissingFirst([_cell(5)])
    d = _get(
        monkeypatch, conn, "/api/health/center-clusters", {**BBOX, "kinds": "hospital"}
    ).json()
    assert d["available"] is False and d["points"] == [] and len(conn.calls) == 1


# --- Hospital ER times (#3136) ---


class _TwoStatements(_Conn):
    """First fetch answers the clusters, the second the ER times (or fails as missing)."""

    def __init__(self, rows, ed_rows=None, ed_missing=False):
        super().__init__(rows)
        self.ed_rows = ed_rows or []
        self.ed_missing = ed_missing

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "hospital_ed_time" in sql:
            if self.ed_missing:
                raise asyncpg.exceptions.UndefinedTableError("hospital_ed_time")
            return self.ed_rows
        return self.rows


def _hospital(rid: str, name: str):
    return {
        **_cell(1, resource_id=rid, name=name, state_code="AL"),
        "kind": "hospital",
        "source": "hifld",
    }


def test_a_hospital_with_a_cms_figure_shows_it_and_one_without_stays_null(monkeypatch):
    import datetime as dt

    conn = _TwoStatements(
        [
            _hospital("hifld:1", "DCH Regional Medical Center"),
            _hospital("hifld:2", "Small Rural Hospital"),
        ],
        ed_rows=[
            {
                "care_location_id": "hifld:1",
                "minutes": 162,
                "period_start": dt.date(2025, 1, 1),
                "period_end": dt.date(2025, 12, 31),
                "source_url": "https://data.cms.gov/provider-data/dataset/yv7e-xc69",
            }
        ],
    )
    d = _get(
        monkeypatch, conn, "/api/health/center-clusters", {**BBOX, "kinds": "hospital"}
    ).json()
    one, two = d["points"]
    assert one["ed_median_minutes"] == 162
    assert (
        one["ed_period_start"] == "2025-01-01" and one["ed_period_end"] == "2025-12-31"
    )
    assert (
        two["ed_median_minutes"] is None and two["ed_period_end"] is None
    )  # never zero
    assert "CMS" in d["ed_attribution"]
    assert d["ed_source_url"] == "https://data.cms.gov/provider-data/dataset/yv7e-xc69"
    _ed_sql, ed_params = conn.calls[1]
    assert ed_params == (["hifld:1", "hifld:2"], "OP_18b")


def test_health_centers_only_never_ask_for_er_times(monkeypatch):
    conn = _TwoStatements([_cell(1, resource_id="hrsa:1", name="Clinic")])
    d = _get(monkeypatch, conn, "/api/health/center-clusters", BBOX).json()
    assert len(conn.calls) == 1
    assert d["ed_attribution"] is None and d["points"][0]["ed_median_minutes"] is None


def test_er_times_not_published_still_draws_the_hospitals(monkeypatch):
    conn = _TwoStatements([_hospital("hifld:1", "DCH")], ed_missing=True)
    r = _get(
        monkeypatch, conn, "/api/health/center-clusters", {**BBOX, "kinds": "hospital"}
    )
    assert r.status_code == 200
    d = r.json()
    assert d["available"] is True and d["points"][0]["ed_median_minutes"] is None
    assert d["ed_attribution"] is None


# --- Care location state counts (#3128) ---


def test_states_count_hospitals_beside_health_centers(monkeypatch):
    rows = [
        {
            "state_code": "AL",
            "centers": 190,
            "hospitals": 120,
            "west": -88.4,
            "south": 30.2,
            "east": -85.0,
            "north": 35.0,
        }
    ]
    conn = _Conn(rows)
    d = _get(monkeypatch, conn, "/api/health/center-states").json()
    assert d["total"] == 190 and d["hospitals_total"] == 120
    assert d["states"][0]["hospitals"] == 120
    assert "FROM care_location" in conn.calls[0][0]


def test_states_before_care_location_is_published_count_health_centers_only(
    monkeypatch,
):
    rows = [
        {
            "state_code": "AL",
            "centers": 190,
            "hospitals": 0,
            "west": -88.4,
            "south": 30.2,
            "east": -85.0,
            "north": 35.0,
        }
    ]
    conn = _MissingFirst(rows)
    d = _get(monkeypatch, conn, "/api/health/center-states").json()
    assert d["available"] is True and d["hospitals_total"] == 0
    assert "FROM homeless_resource" in conn.calls[1][0]
