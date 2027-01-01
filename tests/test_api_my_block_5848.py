"""POST /api/my-block (#5848): counts at every level, nothing borrowed from further out, and no area in a log or an answer.

Every row, code and name here is a test stand-in.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger

from api.routes import my_block
from api.ttl_cache import clear_ttl_cache


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    clear_ttl_cache()

BLOCK = "011250101001002"
GROUP, TRACT, ZIP, PLACE = BLOCK[:12], BLOCK[:11], "35499", "testville_0100000"
SOURCE = {"source_url": "https://example.org/x", "attribution": "© Test"}


def _near(kind: str, **kw: Any) -> dict[str, Any]:
    base = {"kind": kind, "id": f"{kind}:1", "name": "Stand-in", "detail": None, "master_org_id": None, "latitude": 33.2, "longitude": -87.5, "day": None}
    return base | SOURCE | kw


def _out(kind: str, **kw: Any) -> dict[str, Any]:
    base = {"kind": kind, "id": f"o:{kind}", "name": None, "sport": None, "parking_type": None, "access": None, "has_fee": None, "latitude": 33.2,
                "longitude": -87.5, "parking_spaces": None, "accessible_spaces": None, "line_geojson": None}  # fmt: skip
    return base | SOURCE | kw


class _Conn:
    """``counts`` is {(table, code): rows}; ``items`` is {table: rows}. ``fail`` names a table that can't be read."""

    def __init__(self, counts: dict, items: dict | None = None, fail: str | None = None) -> None:
        self.counts, self.items, self.fail, self.calls = counts, items or {}, fail, []

    async def fetchval(self, sql: str, *params: Any) -> Any:
        return ZIP

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        return {"oldest": date(2020, 1, 1), "newest": date(2024, 12, 1)}

    async def fetch(self, sql: str, *params: Any) -> list[dict]:
        table = "outdoor_place" if "outdoor_place" in sql else "nearby_place"
        if table == self.fail:
            raise RuntimeError(f"no {table} for {params[0]}")
        self.calls.append((table, sql, params))
        if "row_number" in sql:
            return [r for r in self.items.get(table, []) if r["kind"] in params[1]]
        return [r for r in self.counts.get((table, params[0]), []) if r["kind"] in params[1]]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self):
        return self


def _n(kind: str, total: int, loose: int = 0) -> dict[str, Any]:
    return {"kind": kind, "total": total, "loose": loose}


def _o(kind: str, total: int, spaces=None, with_spaces=0, meters=None, permit=None, customers=None) -> dict[str, Any]:
    return {"kind": kind, "total": total, "spaces": spaces, "with_spaces": with_spaces, "meters": meters, "permit": permit, "customers": customers}


def _post(monkeypatch: pytest.MonkeyPatch, conn: _Conn, **body: Any):
    async def pool() -> _Conn:
        return conn

    monkeypatch.setattr(my_block, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(my_block.router, prefix="/api")
    return TestClient(app).post("/api/my-block", json=body)


def test_every_level_has_its_own_count_and_an_empty_one_says_zero(monkeypatch):
    conn = _Conn({("nearby_place", TRACT): [_n("camera", 2)], ("nearby_place", ZIP): [_n("camera", 7), _n("food", 1)],
                  ("outdoor_place", ZIP): [_o("parking", 9, 120, 2), _o("bike_path", 3, meters=3218.7)]},
                 {"nearby_place": [_near("camera")]})  # fmt: skip
    r = _post(monkeypatch, conn, block=BLOCK, place=PLACE)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    d = r.json()
    assert [x["level"] for x in d["levels"]] == ["block_group", "tract", "zip", "place"]
    group, tract, zipped, _ = d["levels"]
    assert group["counts"]["camera"] == 0 and set(group["counts"]) == set(my_block.KINDS) - {"nonprofit"}
    assert tract["counts"]["camera"] == 2 and d["level"] == "tract"
    assert (zipped["parking_spaces"], zipped["parking_areas_with_spaces"], zipped["bike_miles"]) == (120, 2, 2.0)
    # no recorded number is null, never 0
    assert tract["parking_spaces"] is None and tract["bike_miles"] is None


def test_a_level_asked_for_is_never_filled_from_further_out(monkeypatch):
    conn = _Conn({("nearby_place", ZIP): [_n("camera", 7)]})
    d = _post(monkeypatch, conn, block_group=GROUP, level="block_group").json()
    assert d["level"] == "block_group" and d["items"] == []


def test_a_nonprofit_is_known_by_zip_and_town_never_by_neighborhood(monkeypatch):
    rows = {"nearby_place": [_near("nonprofit", latitude=None, longitude=None, master_org_id="000000001")]}
    # A row that should not be there is not even asked for at the narrow levels.
    counts = {("nearby_place", code): [_n("nonprofit", 4, 4)] for code in (GROUP, TRACT, ZIP)}
    conn = _Conn(counts, rows)
    d = _post(monkeypatch, conn, block_group=GROUP, kinds=["nonprofit"]).json()
    assert [x["counts"] for x in d["levels"]] == [{}, {}, {"nonprofit": 4}] and d["wider_only"] == ["nonprofit"]
    assert d["level"] == "zip" and d["items"][0]["organization_id"] == "000000001" and d["items"][0]["latitude"] is None
    assert {c[2][0] for c in conn.calls} == {ZIP}
    d = _post(monkeypatch, _Conn(counts, rows), block_group=GROUP, level="tract", kinds=["nonprofit"]).json()
    assert d["items"] == []


def test_records_known_only_by_town_are_said(monkeypatch):
    conn = _Conn({("nearby_place", PLACE): [_n("data_center", 5, 3), _n("nonprofit", 9, 9)]})
    d = _post(monkeypatch, conn, place=PLACE).json()
    assert d["levels"][0]["known_by_town_only"] == {"data_center": 3}


def test_a_town_a_township_and_a_county_are_all_matched():
    assert all(c in my_block._WHERE["place"] for c in ("x.jurisdiction_id", "x.town_jurisdiction_id", "x.county_jurisdiction_id"))


def test_a_time_filter_keeps_whole_months():
    # A crash is stored on the first of its month: June 15 must not drop the crashes of June 20.
    assert "x.day >= date_trunc('month', $3::date)::date" in my_block._PLACE_COUNT
    assert "x.day >= date_trunc('month', $3::date)::date" in my_block._PLACE_ITEMS


def test_parking_says_whose_spaces_they_are(monkeypatch):
    rows = {("outdoor_place", ZIP): [_o("parking", 9, spaces=100, with_spaces=3, permit=60, customers=10)]}
    lv = _post(monkeypatch, _Conn(rows), zip=ZIP, kinds=["parking"]).json()["levels"][0]
    assert (lv["parking_spaces"], lv["parking_spaces_by_permit"], lv["parking_spaces_for_customers"]) == (100, 60, 10)


def test_a_link_that_is_not_one_is_left_out(monkeypatch):
    rows = {"nearby_place": [_near("health", source_url="NOT AVAILABLE"), _near("health", source_url="www.example.org")]}
    d = _post(monkeypatch, _Conn({("nearby_place", ZIP): [_n("health", 2)]}, rows), zip=ZIP).json()
    assert [x["source_url"] for x in d["items"]] == [None, "https://www.example.org"]


def test_the_newest_crash_failing_leaves_the_counts(monkeypatch):
    class Conn(_Conn):
        async def fetchrow(self, sql, *params):
            raise RuntimeError("no")

    d = _post(monkeypatch, Conn({("nearby_place", ZIP): [_n("crash", 2)]}), zip=ZIP, kinds=["crash"]).json()
    assert d["levels"][0]["counts"] == {"crash": 2} and d["newest"] == d["oldest"] == {} and d["unavailable"] == []


def test_a_time_filter_says_which_kinds_have_no_date(monkeypatch):
    conn = _Conn({("nearby_place", ZIP): [_n("crash", 1)]}, {"nearby_place": [_near("crash", day=date(2024, 6, 1))]})
    d = _post(monkeypatch, conn, zip=ZIP, since="2024-01-01", kinds=["crash", "camera", "park"]).json()
    assert d["undated"] == ["camera", "park"] and d["newest"] == {"crash": "2024-12-01"} and d["oldest"] == {"crash": "2020-01-01"}
    assert d["items"][0]["day"] == "2024-06-01"
    assert all(c[2][2] == date(2024, 1, 1) for c in conn.calls if c[0] == "nearby_place")
    assert _post(monkeypatch, conn, zip=ZIP, kinds=["camera"]).json()["undated"] == []


def test_a_table_that_cannot_be_read_is_unavailable_not_none(monkeypatch):
    logs: list[str] = []
    sink = logger.add(lambda m: logs.append(str(m)))
    try:
        conn = _Conn({("nearby_place", ZIP): [_n("camera", 3)]}, {"nearby_place": [_near("camera")]}, fail="outdoor_place")
        d = _post(monkeypatch, conn, zip=ZIP, kinds=["camera", "park"]).json()
    finally:
        logger.remove(sink)
    assert d["unavailable"] == ["park"] and d["levels"][0]["counts"] == {"camera": 3} and len(d["items"]) == 1
    assert logs and ZIP not in "".join(logs)


def test_the_answer_never_repeats_the_area(monkeypatch):
    conn = _Conn({("nearby_place", TRACT): [_n("camera", 1)]}, {"nearby_place": [_near("camera")]})
    text = _post(monkeypatch, conn, block=BLOCK, place=PLACE).text
    assert not any(code in text for code in (BLOCK, GROUP, TRACT, ZIP, PLACE))


def test_unsafe_names_are_left_out(monkeypatch):
    monkeypatch.setattr(my_block, "is_unsafe", lambda *t: "bad" in t)
    rows = {"nearby_place": [_near("nonprofit", name="bad"), _near("nonprofit", name="Good")]}
    d = _post(monkeypatch, _Conn({("nearby_place", ZIP): [_n("nonprofit", 2)]}, rows), zip=ZIP).json()
    assert [x["name"] for x in d["items"]] == ["Good"]


def test_a_parking_area_says_what_the_map_records(monkeypatch):
    rows = {"outdoor_place": [_out("parking", parking_spaces=40, parking_type="multi-storey", access="customers", has_fee=False)]}
    d = _post(monkeypatch, _Conn({("outdoor_place", ZIP): [_o("parking", 1, 40, 1)]}, rows), zip=ZIP, kinds=["parking"]).json()
    assert d["items"][0]["detail"] == "multi-storey · for customers · free" and d["items"][0]["parking_spaces"] == 40


@pytest.mark.parametrize("body", [{}, {"address": "1 Main St", "zip": ZIP}, {"zip": "354"}, {"tract": TRACT, "block": BLOCK},
                                  {"zip": ZIP, "kinds": ["secret"]}])  # fmt: skip
def test_a_bad_request_is_refused(monkeypatch, body):
    assert _post(monkeypatch, _Conn({}), **body).status_code == 422


def test_limit_zero_and_single_level_counts_5947(monkeypatch):
    conn = _Conn({("nearby_place", TRACT): [_n("camera", 2)], ("nearby_place", ZIP): [_n("camera", 7)]},
                 {"nearby_place": [_near("camera")]})
    r = _post(monkeypatch, conn, block=BLOCK, place=PLACE, limit=0)
    assert r.status_code == 200
    d = r.json()
    assert d["items"] == [] and [x["level"] for x in d["levels"]] == ["block_group", "tract", "zip", "place"]
    assert not any("row_number" in sql for _, sql, _ in conn.calls)

    conn2 = _Conn({("nearby_place", ZIP): [_n("camera", 7)]}, {"nearby_place": [_near("camera")]})
    r2 = _post(monkeypatch, conn2, block=BLOCK, place=PLACE, level="zip", kinds=["camera"], limit=5, counts_all_levels=False)
    assert r2.status_code == 200
    d2 = r2.json()
    assert [x["level"] for x in d2["levels"]] == ["zip"]
    assert len(d2["items"]) == 1
    assert {c[2][0] for c in conn2.calls} == {ZIP}
