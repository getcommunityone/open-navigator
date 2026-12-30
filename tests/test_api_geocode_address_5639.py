"""POST /api/geocode/address (#5639): the Maps search box's address lookup, with the address kept nowhere. No network.

The address, the point and the match are made-up test stand-ins.
"""

from __future__ import annotations

import logging
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from api.routes import geocode
from api.telemetry import redact_request_span

ADDRESS = "12345 Zzyzx Test Lane, Testville, ZZ 99999"
LAT, LON = 33.123456, -87.654321
MATCH = {
    "matchedAddress": "12345 ZZYZX TEST LN NW, TESTVILLE, ZZ, 99999",
    "coordinates": {"x": LON, "y": LAT},
    "addressComponents": {"state": "ZZ", "zip": "99999"},
    "geographies": {"Counties": [{"GEOID": "99001", "NAME": "Test County"}]},
}


@pytest.fixture
def ask(monkeypatch):
    """Post a body to the route with the Census Bureau played by ``answer``; returns the response and what Census was asked."""
    asked: list[httpx.URL] = []
    real = httpx.AsyncClient

    def run(answer, body=None, prepare=lambda app: None):
        def census(request: httpx.Request) -> httpx.Response:
            asked.append(request.url)
            if isinstance(answer, Exception):
                raise answer
            return (
                answer
                if isinstance(answer, httpx.Response)
                else httpx.Response(200, json={"result": {"addressMatches": answer}})
            )

        monkeypatch.setattr(geocode.httpx, "AsyncClient", lambda **kw: real(**{"transport": httpx.MockTransport(census), **kw}))
        app = FastAPI()
        app.include_router(geocode.router, prefix="/api")
        prepare(app)
        return TestClient(app).post("/api/geocode/address", json={"address": ADDRESS} if body is None else body)

    run.asked = asked
    return run


def test_an_address_is_looked_up_once_and_answered(ask) -> None:
    r = ask([MATCH, {**MATCH, "matchedAddress": "SECOND, X, ZZ, 1"}])
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json() == {
        "found": True,
        "label": "12345 Zzyzx Test Ln NW, Testville, ZZ 99999",
        "latitude": LAT,
        "longitude": LON,
        "state_code": "ZZ",
        "county_geoid": "99001",
        "zip": "99999",
    }
    assert len(ask.asked) == 1 and ask.asked[0].host == "geocoding.geo.census.gov" and ask.asked[0].params["address"] == ADDRESS


def test_no_match_is_said_and_never_made_up(ask) -> None:
    body = ask([]).json()
    assert body["found"] is False and all(v is None for k, v in body.items() if k != "found")


@pytest.mark.parametrize(
    "answer",
    [
        httpx.ConnectError(f"no route to ?address={ADDRESS}"),
        httpx.Response(500, text=ADDRESS),
        httpx.Response(200, text="<html>"),
        [{"matchedAddress": ADDRESS}],
    ],
)
def test_a_failed_lookup_is_a_503_that_holds_no_address(ask, answer) -> None:
    r = ask(answer)
    assert r.status_code == 503 and "Zzyzx" not in r.text


@pytest.mark.parametrize("body", [{}, {"address": "  1 A  "}, {"address": "x" * 201}, {"address": None}])
def test_a_bad_body_is_refused_without_a_lookup(ask, body) -> None:
    assert ask([MATCH], body).status_code == 422
    assert ask.asked == []


@pytest.mark.parametrize("answer", [[MATCH], httpx.ConnectError(f"no route to ?address={ADDRESS}")])
def test_the_address_reaches_no_log_trace_or_cache(ask, caplog, answer) -> None:
    """Every log level on, the request traced as the API traces it, and the shared place cache looked at after."""
    geocode._cache.clear()
    spans = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level=0)
    try:
        with caplog.at_level(logging.INFO):
            ask(
                answer,
                prepare=lambda app: FastAPIInstrumentor.instrument_app(
                    app, tracer_provider=provider, server_request_hook=redact_request_span
                ),
            )
    finally:
        logger.remove(sink)
    traced = [s.to_json() for s in spans.get_finished_spans()]
    assert any("/api/geocode/address" in s for s in traced)
    said = " ".join([*lines, *(rec.getMessage() for rec in caplog.records), *traced, repr(geocode._cache)])
    for secret in ("Zzyzx", "ZZYZX", "12345", str(LAT), str(LON)):
        assert secret not in said


@pytest.mark.parametrize(
    ("matched", "label"),
    [
        ("1 MAIN ST, TESTVILLE, AL, 99999", "1 Main St, Testville, AL 99999"),
        ("20 1ST AVE SW, MOUNT TEST, GA, 99999", "20 1st Ave SW, Mount Test, GA 99999"),
        ("7 US HWY 11 N, TESTVILLE, AL, 99999", "7 US Hwy 11 N, Testville, AL 99999"),
        ("ODD", "ODD"),
    ],
)
def test_the_label_reads_as_an_address_not_in_capitals(matched, label) -> None:
    assert geocode.address_label(matched) == label


def test_the_api_does_not_trace_the_requests_it_makes() -> None:
    """The Census URL holds the address, so tracing outgoing requests would write it down."""
    source = (Path(__file__).resolve().parents[1] / "api" / "telemetry.py").read_text()
    assert "HTTPXClientInstrumentor" not in source and "instrumentation.httpx" not in source
