"""GET /api/governing-body (#244): city, town or county for an address. No network, no warehouse: fakes.

Census-shaped rows below are test-only stand-ins (made-up GEOIDs in a made-up state).
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI

from api.routes import governing_body as gb

PLACE = {"GEOID": "9900100", "NAME": "Testville city", "FUNCSTAT": "A"}
CDP = {"GEOID": "9900200", "NAME": "Pine CDP", "FUNCSTAT": "S"}
TOWN = {"GEOID": "9900100010", "NAME": "Oak town", "FUNCSTAT": "A"}
DEAD_MCD = {"GEOID": "9900100020", "NAME": "CCD 2", "FUNCSTAT": "S"}
COUNTY = {"GEOID": "99001", "NAME": "Test County", "FUNCSTAT": "A"}


def test_inside_city_limits_the_city_governs() -> None:
    basis, gov, county = gb.pick_bodies({"Incorporated Places": [PLACE], "County Subdivisions": [TOWN], "Counties": [COUNTY]})
    assert basis == "incorporated_place" and gov is PLACE and county is COUNTY


def test_unincorporated_land_in_a_town_state_goes_to_the_town() -> None:
    basis, gov, _ = gb.pick_bodies({"Incorporated Places": [], "County Subdivisions": [TOWN], "Counties": [COUNTY]})
    assert basis == "town_or_township" and gov is TOWN


def test_unincorporated_county_land_goes_to_the_county() -> None:
    basis, gov, county = gb.pick_bodies({"County Subdivisions": [DEAD_MCD], "Counties": [COUNTY]})
    assert basis == "county" and gov is COUNTY and county is COUNTY


def test_a_census_designated_place_never_governs() -> None:
    # a CDP is not in Incorporated Places; a stray inactive row there is ignored too
    basis, gov, _ = gb.pick_bodies({"Incorporated Places": [CDP], "Counties": [COUNTY]})
    assert basis == "county" and gov is COUNTY


def test_no_geographies_is_no_answer() -> None:
    assert gb.pick_bodies({}) == (None, None, None)


def _get(monkeypatch, match: Any, ours: dict | None = None, fail: bool = False) -> httpx.Response:
    async def fake_match(address: str):
        if fail:
            raise httpx.ConnectError("down")
        return match

    async def fake_lookup(geoids: list[str]):
        return {g: v for g, v in (ours or {}).items() if g in geoids}

    monkeypatch.setattr(gb, "census_match", fake_match)
    monkeypatch.setattr(gb, "lookup", fake_lookup)
    app = FastAPI()
    app.include_router(gb.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/governing-body", params={"address": "1 Main St, Testville, ZZ"})

    return asyncio.run(go())


def test_endpoint_names_our_jurisdictions_and_keeps_census_names_when_we_lack_one(monkeypatch) -> None:
    match = {"matchedAddress": "1 MAIN ST, TESTVILLE, ZZ, 99999", "geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}
    ours = {"9900100": {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "municipality", "geoid": "9900100", "state_code": "ZZ"}}
    body = _get(monkeypatch, match, ours).json()
    assert body["basis"] == "incorporated_place" and body["unincorporated"] is False
    assert body["governing"] == {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "municipality", "geoid": "9900100", "state_code": "ZZ"}
    assert body["county"] == {"jurisdiction_id": None, "name": "Test County", "jurisdiction_type": None, "geoid": "99001", "state_code": None}
    assert body["matched_address"].startswith("1 MAIN ST")


def test_unmatched_address_is_an_empty_answer(monkeypatch) -> None:
    body = _get(monkeypatch, None).json()
    assert body["governing"] is None and body["basis"] is None and body["unincorporated"] is None


def test_census_down_is_503(monkeypatch) -> None:
    assert _get(monkeypatch, None, fail=True).status_code == 503


def test_lookups_have_a_rate_limit_rule_and_are_never_response_cached() -> None:
    """#244: each lookup calls the Census Geocoder, so it is rate-limited; the address must never be kept in a cache."""
    from api.main import rate_limit_config, response_cache_config

    rule = rate_limit_config.rules["/api/governing-body"]
    assert rate_limit_config.rule_for("/api/governing-body") is rule
    assert rate_limit_config.rule_for("/api/governing-body/officials") is rule
    assert rule is not rate_limit_config.default
    assert not response_cache_config.matches("/api/governing-body")
    assert not response_cache_config.matches("/api/governing-body/officials")
