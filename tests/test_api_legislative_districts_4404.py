"""POST /api/governing-body/districts (#4404): state senate, state house and U.S. House district for a point.

No network, no warehouse: a stand-in Census server and fake lookups. The rows are test-only stand-ins (made-up GEOIDs in
a made-up state 99).
"""

from __future__ import annotations

import asyncio
import logging

import httpx
import pytest
from fastapi import FastAPI
from loguru import logger
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from api.routes import governing_body as gb
from api.routes import legislative_districts as ld

UPPER = {"GEOID": "99021", "NAME": "State Senate District 21", "BASENAME": "21"}
LOWER = {"GEOID": "99063", "NAME": "State House District 63", "BASENAME": "63"}
CD = {"GEOID": "9907", "NAME": "Congressional District 7", "BASENAME": "7"}
GEOS = {
    "2026 State Legislative Districts - Upper": [UPPER],
    "2026 State Legislative Districts - Lower": [LOWER],
    "120th Congressional Districts": [CD],
    "Counties": [{"GEOID": "99001", "NAME": "Test County"}],
}
LAT, LON = 33.1234, -87.6543
KEPT_WORDS = ("33.1234", "87.6543")
ADDRESS = "12345 Zzyzx Test Lane, Testville, ZZ 99999"


def test_layers_are_found_by_words_that_do_not_change_with_the_year() -> None:
    picked = ld.pick_districts(GEOS)
    assert picked == {"sldu": UPPER, "sldl": LOWER, "cd": CD}
    renamed = {
        "2028 State Legislative Districts - Upper": [UPPER],
        "121st Congressional Districts": [CD],
    }
    assert ld.pick_districts(renamed) == {"sldu": UPPER, "cd": CD}


def test_no_district_layers_is_nothing_picked() -> None:
    assert ld.pick_districts({}) == {}
    assert (
        ld.pick_districts(
            {"Counties": [{"GEOID": "99001"}], "120th Congressional Districts": []}
        )
        == {}
    )


def test_a_district_we_hold_carries_our_label_and_its_members() -> None:
    ours = {
        "sldu:99021": {
            "legislative_district_id": "sldu:99021",
            "district_label": "State Senate District 21",
        }
    }
    members = {
        "sldu:99021": [
            {"member_name": "Test Member", "person_id": "p-1", "role_title": "Senator"}
        ]
    }
    d = ld.to_district("sldu", UPPER, ours, members)
    assert d is not None and d.legislative_district_id == "sldu:99021"
    assert [m.model_dump() for m in d.members] == [
        {"name": "Test Member", "person_id": "p-1", "role_title": "Senator"}
    ]


def test_a_district_we_lack_keeps_the_census_label_and_names_no_one() -> None:
    d = ld.to_district("cd", CD, {}, {})
    assert d is not None and d.legislative_district_id is None
    assert d.district_label == "Congressional District 7" and d.members == []


def _send(
    monkeypatch, handler, json: dict, ours=None, members=None
) -> tuple[httpx.Response, list[httpx.Request]]:
    """The real route and the real Census call, against a stand-in Census server."""
    sent: list[httpx.Request] = []
    real_client = httpx.AsyncClient

    def census(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return handler(request)

    async def fake_lookup(ids: list[str]):
        return (
            {k: v for k, v in (ours or {}).items() if k in ids},
            {k: v for k, v in (members or {}).items() if k in ids},
        )

    monkeypatch.setattr(
        gb.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(census), **kw),
    )
    monkeypatch.setattr(ld, "lookup", fake_lookup)
    app = FastAPI()
    app.include_router(ld.router, prefix="/api")

    async def go():
        async with real_client(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.post("/api/governing-body/districts", json=json)

    return asyncio.run(go()), sent


def test_a_point_gets_all_three_districts_and_the_members_we_hold(monkeypatch) -> None:
    ours = {
        "sldu:99021": {"district_label": "State Senate District 21"},
        "sldl:99063": {"district_label": "State House District 63"},
    }
    members = {
        "sldl:99063": [
            {
                "member_name": "Test Rep",
                "person_id": None,
                "role_title": "Representative",
            }
        ]
    }
    answer = {"result": {"geographies": GEOS}}
    response, sent = _send(
        monkeypatch,
        lambda r: httpx.Response(200, json=answer),
        {"latitude": LAT, "longitude": LON},
        ours,
        members,
    )
    body = response.json()
    assert (
        response.status_code == 200 and response.headers["cache-control"] == "no-store"
    )
    assert (
        body["state_senate"]["legislative_district_id"] == "sldu:99021"
        and body["state_senate"]["members"] == []
    )
    assert body["state_house"]["members"] == [
        {"name": "Test Rep", "person_id": None, "role_title": "Representative"}
    ]
    assert (
        body["us_house"]["district_label"] == "Congressional District 7"
        and body["us_house"]["legislative_district_id"] is None
    )
    assert sent[0].url.params["layers"] == "all"
    assert sent[0].url.params["x"] == str(LON) and sent[0].url.params["y"] == str(LAT)


def test_a_point_outside_every_district_is_an_empty_answer(monkeypatch) -> None:
    empty = {"result": {"geographies": {"Counties": []}}}
    response, _ = _send(
        monkeypatch,
        lambda r: httpx.Response(200, json=empty),
        {"latitude": 0, "longitude": 0},
    )
    assert response.status_code == 200
    assert response.json() == {
        "state_senate": None,
        "state_house": None,
        "us_house": None,
        "source": gb.CENSUS_SOURCE,
    }


def _timeout(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout(f"timed out: {request.url}", request=request)


@pytest.mark.parametrize(
    "census",
    [
        lambda r: httpx.Response(500),
        _timeout,
        lambda r: httpx.Response(200, text="<html>"),
        lambda r: httpx.Response(200, json=[1]),
    ],
    ids=["http-error", "timeout", "not-json", "odd-json"],
)
def test_a_failed_lookup_leaves_no_trace_of_the_reader(
    monkeypatch, caplog, census
) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(ld, "tracer", provider.get_tracer("test"))
    lines: list[str] = []
    sink = logger.add(lines.append, level="TRACE", backtrace=True, diagnose=True)
    caplog.set_level(logging.DEBUG)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # as governing_body sets it
    try:
        response, sent = _send(monkeypatch, census, {"latitude": LAT, "longitude": LON})
    finally:
        logger.remove(sink)
    assert response.status_code == 503 and len(sent) == 1
    spans = exporter.get_finished_spans()
    assert spans and lines
    kept = " ".join([*lines, caplog.text, response.text, *(s.to_json() for s in spans)])
    assert not [w for w in KEPT_WORDS if w in kept]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"address": ADDRESS},
        {"latitude": LAT},
        {"address": ADDRESS, "latitude": LAT, "longitude": LON},
        {"latitude": 91, "longitude": 0},
    ],
)
def test_only_a_point_is_taken_and_an_address_is_refused(
    monkeypatch, body
) -> None:  # #4340
    response, sent = _send(monkeypatch, lambda r: httpx.Response(500), body)
    assert response.status_code == 422 and not sent


def test_no_link_can_carry_the_point() -> None:
    assert {m for r in ld.router.routes for m in r.methods} == {"POST"}


def test_it_shares_the_governing_body_rate_limit_and_is_never_response_cached() -> None:
    from api.main import rate_limit_config, response_cache_config

    rule = rate_limit_config.rules["/api/governing-body"]
    assert rate_limit_config.rule_for("/api/governing-body/districts") is rule
    assert not response_cache_config.matches("/api/governing-body/districts")
