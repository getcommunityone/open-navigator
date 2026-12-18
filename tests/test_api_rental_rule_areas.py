"""GET /api/short-term-rentals/rule-areas (#3102). The pool is mocked."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, date, datetime

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import short_term_rentals as st

SHAPE = {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}


def _row(**o):
    return {
        "place_law_area_id": "p:a", "jurisdiction_id": "p", "jurisdiction_name": "Testville", "state_code": "AL",
        "area_kind": "historic_district", "area_label": "Historic districts", "area_name": "Test Row",
        "rule_type": "special_exception_only", "rule_label": "Needs approval", "palette_key": "limited",
        "rule_text": "Every home needs approval.", "limit_text": None, "section_cite": "Sec. 1",
        "law_url": "https://example.org", "law_effective_on": date(2025, 1, 1), "checked_on": date(2026, 12, 15),
        "geometry": json.dumps(SHAPE), "boundary_map_url": None, "boundary_read_at": datetime(2026, 12, 16, tzinfo=UTC),
        "license_cap": None, "license_cap_scope": None, "license_count": None, "license_count_on": None,
        "license_count_url": None, "place_license_count": None, "place_license_count_what": None,
        "place_license_count_on": None, "place_license_count_url": None,
        **o,
    }  # fmt: skip


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows, self.missing, self.params = rows or [], missing, None

    async def fetch(self, sql, *params):
        self.params = params
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class A:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False

        return A()


def _get(monkeypatch, conn, state="al"):
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(st, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(st.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(
                "/api/short-term-rentals/rule-areas", params={"state_code": state}
            )

    return asyncio.run(go())


def test_areas_group_under_their_place_with_parsed_shapes(monkeypatch):
    conn = _Conn(
        [_row(), _row(place_law_area_id="p:b", area_kind="everywhere", geometry=None)]
    )
    body = _get(monkeypatch, conn).json()
    assert conn.params == ("AL",)
    assert body["available"] is True and len(body["places"]) == 1
    place = body["places"][0]
    assert place["boundary_read_on"] == "2026-12-16"
    assert [a["geometry"] for a in place["areas"]] == [SHAPE, None]
    assert place["areas"][0]["law_effective_on"] == "2025-01-01"


def test_no_law_read_here_is_an_empty_list(monkeypatch):
    assert _get(monkeypatch, _Conn()).json() == {"available": True, "places": []}


def test_unpublished_table_says_unavailable(monkeypatch):
    assert _get(monkeypatch, _Conn(missing=True)).json() == {
        "available": False,
        "places": [],
    }


def test_bad_state_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn(), state="Alabama").status_code == 422


def test_a_cap_and_the_whole_place_count_stay_apart(monkeypatch):
    row = _row(
        license_cap=150,
        license_cap_scope="homes in larger buildings",
        place_license_count=429,
        place_license_count_what="active rentals of every kind",
        place_license_count_on=date(2026, 11, 17),
        place_license_count_url="https://example.org/meeting",
    )
    place = _get(monkeypatch, _Conn([row])).json()["places"][0]
    assert (place["license_count"], place["license_count_on"]) == (429, "2026-11-17")
    area = place["areas"][0]
    assert area["license_cap"] == 150
    # No count against the cap was published: null, never the citywide number.
    assert area["license_count"] is None and area["license_count_on"] is None
