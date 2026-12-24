"""GET /api/lookup/zip/{zip} reads zip_jurisdiction_overlap and applies resolve_zip (#2927).

The DB layer is mocked: ``get_db_pool`` is patched with a fake pool. Rows are synthetic overlap rows used only here.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import zip_lookup as route


def _row(
    layer: str,
    jid: str,
    name: str | None,
    share: float,
    jtype: str = "city",
    zcta: str = "35405",
) -> dict:
    return {
        "zcta": zcta,
        "layer": layer,
        "jurisdiction_id": jid,
        "name": name,
        "jurisdiction_type": jtype,
        "population_share": share,
    }


class _Conn:
    def __init__(
        self,
        rows: list[dict] | Exception,
        districts: list[dict] | Exception | None = None,
        by_boundary: list[dict] | Exception | None = None,
    ):
        self.rows = rows
        self.by_boundary = by_boundary if by_boundary is not None else []
        self.districts = districts if districts is not None else []
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def county_counts(self) -> int:
        return sum("GROUP BY d.county_jurisdiction_id" in sql for sql, _ in self.calls)

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "zip_special_district_overlap" in sql:
            out = self.by_boundary
        else:
            out = self.districts if "special_districts" in sql else self.rows
        if isinstance(out, Exception):
            raise out
        return out


class _Acquire:
    def __init__(self, conn: _Conn):
        self.conn = conn

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_exc: object) -> None:
        return None


class _Pool:
    def __init__(self, conn: _Conn):
        self.conn = conn

    def acquire(self) -> _Acquire:
        return _Acquire(self.conn)


@pytest.fixture
def call(monkeypatch):
    def make(
        rows: list[dict] | Exception,
        zip_code: str,
        districts: list[dict] | Exception | None = None,
        by_boundary: list[dict] | Exception | None = None,
    ):
        conn = _Conn(rows, districts, by_boundary)

        async def fake_pool():
            return _Pool(conn)

        monkeypatch.setattr(route, "get_db_pool", fake_pool)
        app = FastAPI()
        app.include_router(route.router, prefix="/api")

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as c:
                return await c.get(f"/api/lookup/zip/{zip_code}")

        return asyncio.run(go()), conn

    return make


def test_partial_city_zip_asks_place_and_resolves_county(call) -> None:
    rows = [
        _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.62),
        _row("place", "tuscaloosa_01125", "Tuscaloosa County", 0.38, jtype="county"),
        _row("county", "tuscaloosa_01125", "Tuscaloosa County", 1.0, jtype="county"),
    ]
    r, conn = call(rows, "35405-1234")
    assert r.status_code == 200
    body = r.json()
    assert body["zip"] == "35405"
    assert body["available"] is True
    assert conn.calls[0][1] == ("35405",)  # ZIP+4 trimmed before the query
    assert body["resolved"] == [
        {
            "layer": "county",
            "jurisdiction_id": "tuscaloosa_01125",
            "name": "Tuscaloosa County",
            "state_code": None,
        }
    ]
    assert len(body["questions"]) == 1
    q = body["questions"][0]
    assert q["layer"] == "place"
    assert [(c["name"], c["population_share"]) for c in q["choices"]] == [
        ("Tuscaloosa", 0.62),
        ("Tuscaloosa County (unincorporated)", 0.38),
    ]


def test_whole_zip_resolves_without_a_question(call) -> None:
    rows = [
        _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.99, zcta="35401"),
        _row(
            "county",
            "tuscaloosa_01125",
            "Tuscaloosa County",
            1.0,
            jtype="county",
            zcta="35401",
        ),
    ]
    r, _ = call(rows, "35401")
    body = r.json()
    assert body["questions"] == []
    assert [x["name"] for x in body["resolved"]] == ["Tuscaloosa", "Tuscaloosa County"]


def test_a_town_is_told_from_the_city_that_shares_its_name(call) -> None:
    rows = [
        {**_row("place", "a", "Twinville charter", 0.5, jtype="town"), "state_code": "MI"},
        {**_row("place", "b", "Twinville", 0.2), "state_code": "MI"},
        {**_row("place", "c", "Twinville", 0.2, jtype="town"), "state_code": "NY"},
        {**_row("place", "d", "Twin plantation", 0.1, jtype="town"), "state_code": "ME"},
    ]
    r, _ = call(rows, "35405")
    choices = r.json()["questions"][0]["choices"]
    assert [c["label"] for c in choices] == [
        "Twinville charter township", "Twinville", "Twinville (town)", "Twin plantation",
    ]


def test_a_merged_city_is_called_by_its_everyday_name(call) -> None:
    r, _ = call([_row("place", "m", "Metroville (Metro Metroville and Test County)", 1.0)], "35405")
    assert r.json()["resolved"][0]["name"] == "Metroville"


def test_row_without_a_name_is_left_out_not_invented(call) -> None:
    rows = [
        _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.97),
        _row("school_district", "orphan_id", None, 1.0, jtype="school_district"),
    ]
    r, _ = call(rows, "35405")
    body = r.json()
    assert [x["layer"] for x in body["resolved"]] == ["place"]
    assert "orphan_id" not in r.text


def test_zip_with_no_rows_is_available_and_empty(call) -> None:
    r, _ = call([], "99999")
    assert r.status_code == 200
    assert r.json() == {
        "zip": "99999",
        "available": True,
        "resolved": [],
        "questions": [],
        "special_districts": [],
        "districts_by_boundary": [],
    }


def test_missing_mart_is_unavailable_not_an_error(call) -> None:
    r, _ = call(
        asyncpg.exceptions.UndefinedTableError("relation does not exist"), "35401"
    )
    assert r.status_code == 200
    assert r.json() == {
        "zip": "35401",
        "available": False,
        "resolved": [],
        "questions": [],
        "special_districts": [],
        "districts_by_boundary": [],
    }


def test_other_db_error_is_500(call) -> None:
    r, _ = call(RuntimeError("boom"), "35401")
    assert r.status_code == 500


@pytest.mark.parametrize("bad", ["3540", "354011", "abcde", "35401-12"])
def test_bad_zip_is_400_with_no_query(call, bad) -> None:
    r, conn = call([], bad)
    assert r.status_code == 400
    assert conn.calls == []


def test_route_is_mounted_in_the_app() -> None:
    from api.main import app

    assert app.url_path_for("lookup_zip", zip_code="35401") == "/api/lookup/zip/35401"


def _county_zip() -> list[dict]:
    return [
        _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.99, zcta="35401"),
        _row("county", "tuscaloosa_01125", "Tuscaloosa County", 1.0, jtype="county", zcta="35401"),
    ]


def test_no_district_boundaries_counts_the_countys_listed_districts(call) -> None:
    districts = [{"county_jurisdiction_id": "tuscaloosa_01125", "county_name": "Tuscaloosa County", "state_code": "AL", "count": 7}]
    r, conn = call(_county_zip(), "35401", districts)
    body = r.json()
    assert body["special_districts"] == [
        {"county_jurisdiction_id": "tuscaloosa_01125", "county_name": "Tuscaloosa County", "state_code": "AL", "count": 7}
    ]
    sql, params = conn.calls[1]
    assert "special_districts" in sql and params == (["tuscaloosa_01125"],)
    assert "35401" not in params  # the ZIP never reaches the district query


def test_a_zip_with_district_boundaries_gets_no_count(call) -> None:
    rows = [*_county_zip(), _row("special_district:fire", "fire_d1", "North Fire District", 1.0, jtype="special_district", zcta="35401")]
    r, conn = call(rows, "35401", [{"county_jurisdiction_id": "tuscaloosa_01125", "county_name": "x", "state_code": "AL", "count": 7}])
    assert r.json()["special_districts"] == []
    assert conn.county_counts() == 0


def test_no_county_row_means_no_district_query(call) -> None:
    r, conn = call([_row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.99)], "35405")
    assert r.json()["special_districts"] == []
    assert conn.county_counts() == 0


def test_missing_special_districts_table_still_answers(call) -> None:
    r, _ = call(_county_zip(), "35401", asyncpg.exceptions.UndefinedTableError("relation does not exist"))
    assert r.status_code == 200
    body = r.json()
    assert body["special_districts"] == [] and [x["name"] for x in body["resolved"]] == ["Tuscaloosa", "Tuscaloosa County"]


def test_a_failing_count_never_breaks_the_lookup(call) -> None:
    r, _ = call(_county_zip(), "35401", RuntimeError("boom"))
    assert r.status_code == 200 and r.json()["special_districts"] == []


def _by_boundary(jid: str, name: str | None, share: float, function: str = "Local fire protection") -> dict:
    return {"jurisdiction_id": jid, "name": name, "function": function, "state_code": "CO", "population_share": share}


def test_districts_by_boundary_are_a_list_never_a_question(call) -> None:
    found = [
        _by_boundary("lib", "Example Library District", 1.0, "Libraries"),
        _by_boundary("fire", "Example Fire District", 0.6),
        _by_boundary("nameless", None, 0.5),
    ]
    counts = [{"county_jurisdiction_id": "tuscaloosa_01125", "county_name": "Tuscaloosa County", "state_code": "AL", "count": 7}]
    r, conn = call(_county_zip(), "35401", counts, found)
    body = r.json()
    assert [(d["jurisdiction_id"], d["covers_zip"], d["population_share"]) for d in body["districts_by_boundary"]] == [
        ("lib", True, 1.0),
        ("fire", False, 0.6),
    ]
    assert body["questions"] == []
    # Our boundaries are partial, so the county's own list is still offered.
    assert [c["count"] for c in body["special_districts"]] == [7]
    assert next(p for q, p in conn.calls if "zip_special_district_overlap" in q) == ("35401", 0.01)


@pytest.mark.parametrize("error", [asyncpg.exceptions.UndefinedTableError("relation does not exist"), RuntimeError("boom")])
def test_missing_or_failing_boundary_table_still_answers(call, error) -> None:
    r, _ = call(_county_zip(), "35401", None, error)
    assert r.status_code == 200
    assert r.json()["districts_by_boundary"] == [] and len(r.json()["resolved"]) == 2
