"""#1181: GET /api/jurisdictions/county-of?state=&city= from the served crosswalk. The pool is mocked."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import county_of_city as coc


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError(
                "jurisdiction_county_crosswalk"
            )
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


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(coc, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(coc.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/jurisdictions/county-of", params=params)

    return asyncio.run(go())


def test_a_city_with_one_county(monkeypatch) -> None:
    conn = _Conn([{"county_fips": "01125", "county_name": "Tuscaloosa County"}])
    body = _get(monkeypatch, conn, {"state": "al", "city": "  tuscaloosa "}).json()
    assert body == {
        "state_code": "AL",
        "city": "tuscaloosa",
        "county_name": "Tuscaloosa County",
        "county_fips": "01125",
        "matched": "one",
    }
    assert conn.calls[0][1] == ("AL", "tuscaloosa")


def test_a_city_with_no_county_on_record(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([]), {"state": "AL", "city": "Nowhere"}).json()
    assert (
        body["matched"] == "none"
        and body["county_fips"] is None
        and body["county_name"] is None
    )


def test_a_name_in_two_counties_is_not_guessed(monkeypatch) -> None:
    rows = [
        {"county_fips": "01001", "county_name": "A County"},
        {"county_fips": "01003", "county_name": "B County"},
    ]
    body = _get(monkeypatch, _Conn(rows), {"state": "AL", "city": "Twin"}).json()
    assert body["matched"] == "ambiguous" and body["county_fips"] is None


def test_a_county_with_no_name_keeps_its_fips(monkeypatch) -> None:
    body = _get(
        monkeypatch,
        _Conn([{"county_fips": "01125", "county_name": None}]),
        {"state": "AL", "city": "X"},
    ).json()
    assert (
        body["matched"] == "one"
        and body["county_fips"] == "01125"
        and body["county_name"] is None
    )


def test_crosswalk_missing_is_unavailable(monkeypatch) -> None:
    resp = _get(monkeypatch, _Conn(missing=True), {"state": "AL", "city": "Tuscaloosa"})
    assert resp.status_code == 200 and resp.json()["matched"] == "unavailable"


def test_bad_input_is_400(monkeypatch) -> None:
    assert (
        _get(
            monkeypatch, _Conn(), {"state": "Alabama", "city": "Tuscaloosa"}
        ).status_code
        == 400
    )
    assert (
        _get(monkeypatch, _Conn(), {"state": "AL", "city": "<script>"}).status_code
        == 400
    )


def test_route_is_on_the_app() -> None:
    from api.main import app

    assert any(
        getattr(r, "path", "") == "/api/jurisdictions/county-of" for r in app.routes
    )
