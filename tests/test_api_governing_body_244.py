"""POST /api/governing-body (#244): city, town or county for a point. No network, no warehouse: fakes.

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
    async def fake_point(latitude: float, longitude: float):
        if fail:
            raise httpx.ConnectError("down")
        return match

    async def fake_lookup(geoids: list[str]):
        return {g: v for g, v in (ours or {}).items() if g in geoids}

    monkeypatch.setattr(gb, "census_point", fake_point)
    monkeypatch.setattr(gb, "lookup", fake_lookup)
    app = FastAPI()
    app.include_router(gb.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post("/api/governing-body", json={"latitude": 33.1, "longitude": -87.6})

    return asyncio.run(go())


def test_endpoint_names_our_jurisdictions_and_keeps_census_names_when_we_lack_one(monkeypatch) -> None:
    match = {"Incorporated Places": [PLACE], "Counties": [COUNTY]}
    ours = {"9900100": {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "municipality", "geoid": "9900100", "state_code": "ZZ"}}
    body = _get(monkeypatch, match, ours).json()
    assert body["basis"] == "incorporated_place" and body["unincorporated"] is False
    assert body["governing"] == {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "municipality", "geoid": "9900100", "state_code": "ZZ"}
    assert body["county"] == {"jurisdiction_id": None, "name": "Test County", "jurisdiction_type": None, "geoid": "99001", "state_code": None}
    assert "matched_address" not in body


class _Rows:
    """A pool whose ``fetch`` answers from made-up rows, keeping those the query asks for by GEOID and kind."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows

    def acquire(self) -> _Rows:
        return self

    async def __aenter__(self) -> _Rows:
        return self

    async def __aexit__(self, *_a: Any) -> bool:
        return False

    async def fetch(self, sql: str, geoids: list[str], types: list[str]) -> list[dict]:
        assert "geoid = ANY($1::text[])" in sql and "jurisdiction_type = ANY($2::text[])" in sql
        return [r for r in self.rows if r["geoid"] in geoids and r["jurisdiction_type"] in types]


@pytest.mark.parametrize("school_first", [True, False])
def test_a_school_district_with_the_citys_geoid_never_governs(monkeypatch, school_first: bool) -> None:  # #5586
    city = {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "city", "geoid": "9900100", "state_code": "ZZ"}
    school = {"jurisdiction_id": "sample_isd_9900100", "name": "Sample ISD", "jurisdiction_type": "school_district", "geoid": "9900100", "state_code": "ZZ"}
    county = {"jurisdiction_id": "test_99001", "name": "Test County", "jurisdiction_type": "county", "geoid": "99001", "state_code": "ZZ"}

    async def pool() -> _Rows:
        return _Rows([school, city, county] if school_first else [city, school, county])

    monkeypatch.setattr(gb, "get_db_pool", pool)
    ours = asyncio.run(gb.lookup(["9900100", "99001"]))
    assert ours == {"9900100": city, "99001": county}


def test_a_geoid_only_a_school_district_has_keeps_the_census_name(monkeypatch) -> None:  # #5586
    async def pool() -> _Rows:
        return _Rows([{"jurisdiction_id": "x", "name": "Sample ISD", "jurisdiction_type": "school_district", "geoid": "9900100", "state_code": "ZZ"}])

    monkeypatch.setattr(gb, "get_db_pool", pool)
    ours = asyncio.run(gb.lookup(["9900100"]))
    body = gb.to_body(PLACE, ours)
    assert ours == {} and body is not None and body.name == "Testville city" and body.jurisdiction_id is None


def test_unmatched_point_is_an_empty_answer(monkeypatch) -> None:
    body = _get(monkeypatch, None).json()
    assert body["governing"] is None and body["basis"] is None and body["unincorporated"] is None


def test_census_down_is_503(monkeypatch) -> None:
    assert _get(monkeypatch, None, fail=True).status_code == 503


def test_lookups_have_a_rate_limit_rule_and_are_never_response_cached() -> None:
    """#244: each lookup calls the Census Geocoder, so it is rate-limited; the point must never be kept in a cache."""
    from api.main import rate_limit_config, response_cache_config

    rule = rate_limit_config.rules["/api/governing-body"]
    assert rate_limit_config.rule_for("/api/governing-body") is rule
    assert rate_limit_config.rule_for("/api/governing-body/officials") is rule
    assert rule is not rate_limit_config.default
    assert not response_cache_config.matches("/api/governing-body")
    assert not response_cache_config.matches("/api/governing-body/officials")


# ------------------------------------------------------------------------------ #4312: the point is never kept
ADDRESS = "12345 Zzyzx Test Lane, Testville, ZZ 99999"
LAT, LON = 33.1234, -87.6543
KEPT_WORDS = ("33.1234", "87.6543")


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


@pytest.mark.parametrize("path", ["/api/governing-body", "/api/governing-body/officials"])
@pytest.mark.parametrize(
    "census",
    [lambda r: httpx.Response(500), _timeout, lambda r: httpx.Response(200, text="<html>"), lambda r: httpx.Response(200, json=[1])],
    ids=["http-error", "timeout", "not-json", "odd-json"],
)
def test_a_failed_lookup_leaves_no_trace_of_the_reader(monkeypatch, caplog, path, census) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(gb, "tracer", provider.get_tracer("test"))
    lines: list[str] = []
    sink = logger.add(lines.append, level="TRACE", backtrace=True, diagnose=True)
    caplog.set_level(logging.DEBUG)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # as the module sets it
    try:
        response, sent = _send(monkeypatch, census, {"latitude": LAT, "longitude": LON}, path)
    finally:
        logger.remove(sink)
    assert response.status_code == 503 and len(sent) == 1
    spans = exporter.get_finished_spans()
    assert spans and lines
    kept = " ".join([*lines, caplog.text, response.text, *(s.to_json() for s in spans)])
    assert not [w for w in KEPT_WORDS if w in kept]


def test_a_point_is_answered(monkeypatch) -> None:
    answer = {"result": {"geographies": {"Incorporated Places": [PLACE], "Counties": [COUNTY]}}}
    response, sent = _send(monkeypatch, lambda r: httpx.Response(200, json=answer), {"latitude": LAT, "longitude": LON})
    body = response.json()
    assert body["basis"] == "incorporated_place"
    assert sent[0].url.params["x"] == str(LON) and sent[0].url.params["y"] == str(LAT)
    assert response.headers["cache-control"] == "no-store"


def test_a_point_outside_every_area_is_an_empty_answer(monkeypatch) -> None:
    empty = {"result": {"geographies": {"Incorporated Places": [], "Counties": []}}}
    response, _ = _send(monkeypatch, lambda r: httpx.Response(200, json=empty), {"latitude": 0, "longitude": 0})
    assert response.status_code == 200 and response.json()["governing"] is None


@pytest.mark.parametrize(
    "body", [{}, {"address": ADDRESS}, {"latitude": LAT}, {"address": ADDRESS, "latitude": LAT, "longitude": LON}, {"latitude": 91, "longitude": 0}]
)
@pytest.mark.parametrize("path", ["/api/governing-body", "/api/governing-body/officials"])
def test_only_a_point_is_taken_and_an_address_is_refused(monkeypatch, body, path) -> None:  # #4340
    response, sent = _send(monkeypatch, lambda r: httpx.Response(500), body, path)
    assert response.status_code == 422 and not sent


def test_no_link_can_carry_the_point() -> None:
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
