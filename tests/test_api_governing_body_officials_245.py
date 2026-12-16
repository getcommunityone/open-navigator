"""GET /api/governing-body/officials (#245): the officials of the body that governs an address. Fakes only.

Census-shaped rows and officials below are test-only stand-ins (made-up names, GEOIDs and contacts).
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import governing_body as gb

PLACE = {"GEOID": "0199001", "NAME": "Testville city", "FUNCSTAT": "A"}
COUNTY = {"GEOID": "01990", "NAME": "Test County", "FUNCSTAT": "A"}


def _row(**kw) -> dict[str, Any]:
    base = {
        "id": "ocd-person/test-1",
        "full_name": "Pat Example",
        "title": "Mayor",
        "district": None,
        "phone": "205-555-0100",
        "email": "mayor@testville.example",
        "website_url": "https://testville.example",
        "email_source_url": None,
        "jurisdiction": "Testville Government",
        "state_code": "AL",
    }
    base.update(kw)
    return base


class FakeConn:
    def __init__(self, rows, calls, missing):
        self.rows, self.calls, self.missing = rows, calls, missing

    async def fetch(self, sql, *args):
        self.calls.append((sql, args))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("contact_official")
        return self.rows


class FakePool:
    def __init__(self, rows, calls, missing=False):
        self.conn = FakeConn(rows, calls, missing)

    def acquire(self):
        pool = self

        class _Ctx:
            async def __aenter__(self):
                return pool.conn

            async def __aexit__(self, *exc):
                return False

        return _Ctx()


def _get(monkeypatch, match, *, rows=(), ours=None, missing=False):
    calls: list = []

    async def fake_match(address: str):
        return match

    async def fake_lookup(geoids):
        return {g: v for g, v in (ours or {}).items() if g in geoids}

    async def fake_pool():
        return FakePool(list(rows), calls, missing)

    monkeypatch.setattr(gb, "census_match", fake_match)
    monkeypatch.setattr(gb, "lookup", fake_lookup)
    monkeypatch.setattr(gb, "get_db_pool", fake_pool)
    app = FastAPI()
    app.include_router(gb.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(
                "/api/governing-body/officials",
                params={"address": "1 Main St, Testville, AL"},
            )

    return asyncio.run(go()), calls


def test_place_key_drops_the_kind_of_place() -> None:
    assert gb.place_key("Testville city") == "Testville"
    assert gb.place_key("Oak Bluffs town") == "Oak Bluffs"
    assert gb.place_key("City") == "City"


def test_city_limits_list_the_city_officials(monkeypatch) -> None:
    match = {
        "matchedAddress": "1 MAIN ST",
        "geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]},
    }
    rows = [
        _row(),
        _row(
            id="ocd-person/test-2",
            full_name="Sam Sample",
            title="Council Member",
            district="District 3",
            phone=None,
            email="d3@testville.example",
        ),
    ]
    res, calls = _get(monkeypatch, match, rows=rows)
    assert res.status_code == 200
    body = res.json()
    assert body["basis"] == "incorporated_place"
    assert body["available"] is True
    assert [o["name"] for o in body["officials"]] == ["Pat Example", "Sam Sample"]
    assert body["officials"][1]["district"] == "District 3"
    assert body["officials"][0]["contact_url"] == "https://testville.example"
    sql, args = calls[0]
    assert "office IN ('government', 'executive')" in sql
    # The state comes from the GEOID when we don't hold the body; the Census "city" word is dropped.
    assert args[:2] == ("AL", "Testville")
    assert "district your address" in body["note"]


def test_unincorporated_land_lists_the_county_officers(monkeypatch) -> None:
    match = {"matchedAddress": "9 RURAL RD", "geographies": {"Counties": [COUNTY]}}
    rows = [
        _row(
            full_name="Chris Commissioner",
            title="County Commissioner",
            jurisdiction="Test County",
        )
    ]
    res, calls = _get(monkeypatch, match, rows=rows)
    body = res.json()
    assert body["basis"] == "county"
    sql, args = calls[0]
    assert "office = 'county'" in sql
    assert args[:2] == ("AL", "Test")
    assert body["officials"][0]["office"] == "County Commissioner"


def test_our_state_code_wins_over_the_geoid(monkeypatch) -> None:
    match = {"geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}
    ours = {
        "0199001": {
            "jurisdiction_id": "testville_0199001",
            "name": "Testville",
            "jurisdiction_type": "municipality",
            "geoid": "0199001",
            "state_code": "AL",
        }
    }
    _res, calls = _get(monkeypatch, match, ours=ours)
    assert calls[0][1][:2] == ("AL", "Testville")


def test_no_officials_says_so_and_invents_none(monkeypatch) -> None:
    match = {"geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}
    body = _get(monkeypatch, match, rows=[])[0].json()
    assert body["officials"] == []
    assert body["available"] is True
    assert "no officials" in body["note"].lower()


def test_unpublished_table_is_unavailable(monkeypatch) -> None:
    match = {"geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}
    body = _get(monkeypatch, match, missing=True)[0].json()
    assert body["available"] is False
    assert body["officials"] == []


def test_unmatched_address_returns_nothing(monkeypatch) -> None:
    res, calls = _get(monkeypatch, None)
    body = res.json()
    assert body["governing"] is None and body["officials"] == []
    assert calls == []


def test_unknown_state_is_unavailable(monkeypatch) -> None:
    odd = {"GEOID": "9900100", "NAME": "Nowhere city", "FUNCSTAT": "A"}
    match = {
        "geographies": {
            "Incorporated Places": [odd],
            "Counties": [{"GEOID": "99001", "NAME": "X County"}],
        }
    }
    res, calls = _get(monkeypatch, match)
    assert res.json()["available"] is False
    assert calls == []
