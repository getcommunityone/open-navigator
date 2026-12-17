"""POST /api/governing-body (#244): city, town or county for an address or a point. No network, no warehouse: fakes.

Census-shaped rows below are test-only stand-ins (made-up GEOIDs in a made-up state).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from loguru import logger
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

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
            return await c.post("/api/governing-body", json={"address": "1 Main St, Testville, ZZ"})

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


# ------------------------------------------------------------------------------ #4312: the address is never kept
ADDRESS = "12345 Zzyzx Test Lane, Testville, ZZ 99999"
LAT, LON = 33.1234, -87.6543
KEPT_WORDS = ("Zzyzx", "12345", "33.1234", "87.6543")


def _send(monkeypatch, handler, json: dict, path: str = "/api/governing-body") -> tuple[httpx.Response, list[httpx.Request]]:
    """The real route and the real Census call, against a stand-in Census server."""
    sent: list[httpx.Request] = []
    real_client = httpx.AsyncClient

    def census(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return handler(request)

    async def no_rows(geoids: list[str]):
        return {}

    monkeypatch.setattr(gb.httpx, "AsyncClient", lambda **kw: real_client(transport=httpx.MockTransport(census), **kw))
    monkeypatch.setattr(gb, "lookup", no_rows)
    app = FastAPI()
    app.include_router(gb.router, prefix="/api")

    async def go():
        async with real_client(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post(path, json=json)

    return asyncio.run(go()), sent


def _timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout(f"timed out: {request.url}", request=request)


@pytest.mark.parametrize("where", [{"address": ADDRESS}, {"latitude": LAT, "longitude": LON}], ids=["address", "point"])
@pytest.mark.parametrize("path", ["/api/governing-body", "/api/governing-body/officials"])
@pytest.mark.parametrize(
    "census",
    [lambda r: httpx.Response(500), _timeout, lambda r: httpx.Response(200, text="<html>"), lambda r: httpx.Response(200, json=[1])],
    ids=["http-error", "timeout", "not-json", "odd-json"],
)
def test_a_failed_lookup_leaves_no_trace_of_the_reader(monkeypatch, caplog, where, path, census) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(gb, "tracer", provider.get_tracer("test"))
    lines: list[str] = []
    sink = logger.add(lines.append, level="TRACE", backtrace=True, diagnose=True)
    caplog.set_level(logging.DEBUG)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # as the module sets it
    try:
        response, sent = _send(monkeypatch, census, where, path)
    finally:
        logger.remove(sink)
    assert response.status_code == 503 and len(sent) == 1
    spans = exporter.get_finished_spans()
    assert spans and lines
    kept = " ".join([*lines, caplog.text, response.text, *(s.to_json() for s in spans)])
    assert not [w for w in KEPT_WORDS if w in kept]


def test_a_point_is_answered_like_an_address(monkeypatch) -> None:
    answer = {"result": {"geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}}
    response, sent = _send(monkeypatch, lambda r: httpx.Response(200, json=answer), {"latitude": LAT, "longitude": LON})
    body = response.json()
    assert body["basis"] == "incorporated_place" and body["matched_address"] is None
    assert sent[0].url.params["x"] == str(LON) and sent[0].url.params["y"] == str(LAT)
    assert response.headers["cache-control"] == "no-store"


def test_a_point_outside_every_area_is_an_empty_answer(monkeypatch) -> None:
    empty = {"result": {"geographies": {"Incorporated Places": [], "Counties": []}}}
    response, _ = _send(monkeypatch, lambda r: httpx.Response(200, json=empty), {"latitude": 0, "longitude": 0})
    assert response.status_code == 200 and response.json()["governing"] is None


@pytest.mark.parametrize(
    "body", [{}, {"address": "      "}, {"latitude": LAT}, {"address": ADDRESS, "latitude": LAT, "longitude": LON}, {"address": ADDRESS, "latitude": LAT}]
)
def test_one_question_at_a_time(monkeypatch, body) -> None:
    response, sent = _send(monkeypatch, lambda r: httpx.Response(500), body)
    assert response.status_code == 422 and not sent


def test_no_link_can_carry_the_address() -> None:
    methods = {m for r in gb.router.routes for m in r.methods}
    assert methods == {"POST"}


def test_a_crash_on_the_zip_lookup_logs_no_zip() -> None:
    from types import SimpleNamespace

    from starlette.requests import Request

    from api import main

    scope = {"type": "http", "method": "GET", "path": "/api/lookup/zip/99999", "query_string": b"", "headers": [],
             "server": ("t", 80), "scheme": "http", "app": SimpleNamespace(state=SimpleNamespace())}
    lines: list[str] = []
    sink = logger.add(lines.append, level="TRACE")
    try:
        asyncio.run(main.internal_server_error_handler(Request(scope), RuntimeError("boom")))
    finally:
        logger.remove(sink)
    assert any("boom" in line for line in lines) and "99999" not in " ".join(lines)
