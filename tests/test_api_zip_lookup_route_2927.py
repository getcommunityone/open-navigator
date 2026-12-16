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
    def __init__(self, rows: list[dict] | Exception):
        self.rows = rows
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows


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
    def make(rows: list[dict] | Exception, zip_code: str):
        conn = _Conn(rows)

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
