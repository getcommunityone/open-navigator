"""POST /api/near-home/find (#6107): the block of an address, or the blocks at a corner, named by their streets. No network.

Every place, street and point below is a made-up test stand-in: a square grid of streets round a point.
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

from api import block_finder as bf
from api.routes import near_home as nh

TYPED = "12345 Zzyzx Test Lane, Testville, ZZ 99999"
LON, LAT = -87.0, 33.0
STEP = 0.001  # about 93 m east, 111 m north
BLOCKS = {"990010001001001": (0, 0), "990010001001002": (0, -1), "990010001001003": (-1, -1), "990010001001004": (-1, 0)}


def block_feature(geoid: str, x: int, y: int, size: float = STEP) -> dict[str, Any]:
    w, s = LON + x * STEP, LAT + y * STEP
    ring = [[w, s], [w + size, s], [w + size, s + size], [w, s + size], [w, s]]
    return {
        "properties": {"GEOID": geoid, "INTPTLAT": f"+{s + size / 2:.7f}", "INTPTLON": f"{w + size / 2:.7f}"},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def road(name: str, a: tuple[float, float], b: tuple[float, float], kind: str = "S1400") -> dict[str, Any]:
    path = [[LON + a[0] * STEP, LAT + a[1] * STEP], [LON + b[0] * STEP, LAT + b[1] * STEP]]
    return {"attributes": {"NAME": name, "MTFCC": kind}, "geometry": {"paths": [path]}}


ROADS = [
    road("1st St", (-1, -1), (1, -1)), road("2nd St", (-1, 0), (1, 0)), road("3rd St", (-1, 1), (1, 1)),
    road("Oak Ave", (-1, -1), (-1, 1)), road("Elm Ave", (0, -1), (0, 1)), road("Ash Ave", (1, -1), (1, 1)),
    road("State Rte 9", (-1, 0), (1, 0), "S1200"), road("Null", (0, 0), (0, 1)), road("Back Alley", (0, 0), (1, 0)),
]  # fmt: skip
CORNER = {
    "matchedAddress": "ELM AVE & 2ND ST, TESTVILLE, ZZ, 99999",
    "coordinates": {"x": LON, "y": LAT},
    "geographies": {nh.BLOCKS: [{"GEOID": "990010001001001", "INTPTLAT": "+33.0005", "INTPTLON": "-086.9995"}]},
}
ADDRESS = {**CORNER, "matchedAddress": "12345 ZZYZX TEST LN, TESTVILLE, ZZ, 99999", "coordinates": {"x": LON + 0.00012, "y": LAT + 0.00034}}


def find(monkeypatch, match: Any, *, maps: Any = None, place: str = TYPED) -> httpx.Response:
    async def census(_address: str, layers: str = "") -> Any:
        assert layers == nh.BLOCKS
        if isinstance(match, Exception):
            raise match
        return match

    async def ask(url: str, **params: Any) -> dict[str, Any]:
        if isinstance(maps, Exception) or (maps and url in maps):
            raise httpx.ReadTimeout(f"no answer for {params}")
        if url == bf.ROADS:
            return {"results": ROADS}
        return {"features": [block_feature(g, *at) for g, at in BLOCKS.items() if params.get("where", g).find(g) >= 0]}

    monkeypatch.setattr(nh, "census_address", census)
    monkeypatch.setattr(bf, "_ask", ask)
    app = FastAPI()
    app.include_router(nh.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post("/api/near-home/find", json={"place": place})

    return asyncio.run(go())


def test_a_corner_lists_the_blocks_that_meet_there_by_side_and_streets(monkeypatch) -> None:
    r = find(monkeypatch, CORNER)
    body = r.json()
    assert r.headers["cache-control"] == "no-store"
    assert (body["matched"], body["kind"], body["label"]) == (True, "corner", "Elm Ave & 2nd St, Testville, ZZ 99999")
    assert body["corner"] == [LON, LAT]
    assert [(b["side"], b["name"]) for b in body["blocks"]] == [
        ("northeast", "the Census block bounded by 2nd St, 3rd St, Ash Ave and Elm Ave"),
        ("southeast", "the Census block bounded by 1st St, 2nd St, Ash Ave and Elm Ave"),
        ("southwest", "the Census block bounded by 1st St, 2nd St, Elm Ave and Oak Ave"),
        ("northwest", "the Census block bounded by 2nd St, 3rd St, Elm Ave and Oak Ave"),
    ]
    assert {"Null", "Back Alley"}.isdisjoint(s["name"] for s in body["streets"])


def test_an_address_gives_its_one_block_and_where_the_home_is_for_its_own_reader(monkeypatch) -> None:
    r = find(monkeypatch, ADDRESS)
    body = r.json()
    assert (body["kind"], body["corner"], len(body["blocks"])) == ("address", None, 1)
    block = body["blocks"][0]
    assert (block["geoid"], block["side"]) == ("990010001001001", None)
    assert (block["latitude"], block["longitude"]) == (pytest.approx(33.0005), pytest.approx(-86.9995))
    assert body["home"] == [pytest.approx(LON + 0.00012), pytest.approx(LAT + 0.00034)]
    assert r.headers["cache-control"] == "no-store"
    assert find(monkeypatch, CORNER).json()["home"] is None


def test_an_address_still_has_its_block_when_the_map_service_is_down(monkeypatch) -> None:
    body = find(monkeypatch, ADDRESS, maps=httpx.ReadTimeout("x")).json()
    assert body["matched"] and body["blocks"][0]["geoid"] == "990010001001001"
    assert body["blocks"][0]["name"] is None and body["blocks"][0]["outline"] == []


def test_a_corner_without_streets_still_has_its_blocks_and_without_blocks_is_a_503(monkeypatch) -> None:
    body = find(monkeypatch, CORNER, maps=(bf.ROADS,)).json()
    assert [b["name"] for b in body["blocks"]] == [None] * 4
    assert find(monkeypatch, CORNER, maps=(bf.BLOCK_LAYER,)).status_code == 503


def test_nothing_found_and_a_text_too_short(monkeypatch) -> None:
    assert find(monkeypatch, None).json()["matched"] is False
    assert find(monkeypatch, None, place=" ab ").status_code == 422


def test_what_was_typed_reaches_no_log_span_or_error(monkeypatch, caplog) -> None:
    spans = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    monkeypatch.setattr(nh, "tracer", provider.get_tracer("t"))
    lines: list[str] = []
    sink = logger.add(lines.append, level="TRACE")
    caplog.set_level(logging.DEBUG)
    try:
        down = find(monkeypatch, httpx.ConnectError(f"failed for {TYPED}"))
        find(monkeypatch, ADDRESS, maps=httpx.ReadTimeout("x"))
    finally:
        logger.remove(sink)
    assert down.status_code == 503
    told = " ".join([down.text, *lines, caplog.text, *(s.to_json() for s in spans.get_finished_spans())])
    assert spans.get_finished_spans()
    for private in ("Zzyzx", "ZZYZX", "990010001001001", "33.0005", "33.00034", "86.99988"):
        assert private not in told


def test_a_block_with_streets_on_little_of_it_is_along_them_and_with_none_has_no_name() -> None:
    block = bf.read_blocks([block_feature("990010001001001", 0, 0)])[0]
    assert bf.block_name(block, bf.read_streets(ROADS[1:2])) == "the Census block along 2nd St"
    assert bf.block_name(block, []) is None


def test_a_huge_block_is_measured_at_a_few_hundred_points() -> None:
    ring = bf.in_meters(bf.read_blocks([block_feature("990010001001001", 0, 0, size=0.5)])[0].rings[0], (LON, LAT))
    around = 2 * (0.5 * bf.METERS_PER_DEGREE) * 2
    assert len(bf._samples(ring, around / bf.MOST_SAMPLES)) <= bf.MOST_SAMPLES


def test_a_big_block_with_only_short_roads_beside_it_takes_the_longest_two() -> None:
    block = bf.read_blocks([block_feature("990010001001001", 0, 0)])[0]
    short = [road("A Ln", (0.2, 0), (0.37, 0)), road("B Ln", (0.5, 0), (0.64, 0)), road("C Ln", (0.8, 0), (0.86, 0))]
    assert bf.block_name(block, bf.read_streets(short)) == "the Census block along A Ln and B Ln"


def test_a_strip_between_two_lanes_is_not_a_block_at_the_corner() -> None:
    blocks = bf.read_blocks([block_feature("990010001001001", 0, 0), block_feature("990010001001009", 0, 0, size=0.0002)])
    assert set(bf.sides_of((LON, LAT), blocks)) == {"990010001001001"}


def test_a_stalled_request_is_sent_again(monkeypatch) -> None:
    sent: list[int] = []

    class Client:
        def __init__(self, **_kw: Any) -> None: ...
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a: object) -> None: ...
        async def get(self, _url: str, params: dict[str, Any]) -> httpx.Response:
            sent.append(1)
            if len(sent) < 3:
                raise httpx.ReadTimeout("stalled")
            return httpx.Response(200, json={"features": []}, request=httpx.Request("GET", "http://t"))

    monkeypatch.setattr(bf.httpx, "AsyncClient", Client)
    assert asyncio.run(bf._ask("http://t")) == {"features": []}
    assert len(sent) == 3


def test_look_ups_are_rate_limited() -> None:
    from api.main import rate_limit_config, response_cache_config

    assert rate_limit_config.rule_for("/api/near-home/find") is not rate_limit_config.default
    assert not response_cache_config.matches("/api/near-home/find")
