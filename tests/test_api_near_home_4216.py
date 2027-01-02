"""POST /api/near-home (#4216): records within a mile of a point, or in a ZIP code, with the point used once. No network, no warehouse.

The points and the rows below are made-up test stand-ins.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI
from loguru import logger
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from api.routes import governing_body as gb
from api.routes import near_home as nh

ADDRESS = "12345 Zzyzx Test Lane, Testville, ZZ 99999"
LAT, LON = 33.123456, -87.654321
POINT = {"latitude": LAT, "longitude": LON}
MATCH = {
    "Incorporated Places": [{"GEOID": "9900100", "NAME": "Testville city", "FUNCSTAT": "A"}],
    "Counties": [{"GEOID": "99001", "NAME": "Test County", "FUNCSTAT": "A"}],
    "Census Block Groups": [{"GEOID": "990010001001"}],
    "2020 Census Blocks": [{"GEOID": "990010001001053"}],
}


def row(id_: str, miles: float | None = 0.24, total: int = 1, **over: Any) -> dict[str, Any]:
    return {"id": id_, "name": f"Name {id_}", "detail": None, "phone": None, "day": None, "source_url": None,
            "miles": miles, "total": total, "state_code": "ZZ", "jurisdiction_name": "Testville", "location_is_approximate": False,
            "jurisdiction_type": "city", "decision_statement": None, **over}


class Conn:
    """Answers by the table a query reads; a table in ``broken`` raises."""

    def __init__(self, rows: dict[str, list[dict]] | None = None, broken: tuple[str, ...] = (), zip_known: bool = True) -> None:
        self.rows, self.broken, self.zip_known = rows or {}, broken, zip_known
        self.calls: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *args: Any) -> list[dict]:
        self.calls.append((sql, args))
        for table in self.broken:
            if f"FROM {table} " in sql:
                raise asyncpg.PostgresError(f"bad value {LAT} {LON}")
        key = "shelter" if "= 'shelter'" in sql else next((k for k in self.rows if f"FROM {k} " in sql), "")
        return self.rows.get(key, [])

    async def fetchval(self, sql: str, *args: Any) -> int | str | None:
        if "zip_census_area" in sql:  # #6098
            self.calls.append((sql, args))
            if "zip_census_area" in self.broken:
                raise asyncpg.PostgresError(f"bad value {args}")
            return "the Census block bounded by Oak St and Elm St (ZIP 99999)"
        return 1 if self.zip_known else None


def ask(
    monkeypatch, conn: Conn, body: dict[str, Any] = POINT, match: Any = MATCH, transport: Any = None, path: str = "/api/near-home"
) -> httpx.Response:
    class Pool:
        @asynccontextmanager
        async def acquire(self):
            yield conn

    async def pool():
        return Pool()

    async def fake_point(_lat: float, _lon: float, _layers: tuple[str, ...] = ()):
        if isinstance(match, Exception):
            raise match
        return match

    async def fake_lookup(_geoids: list[str]):
        return {"9900100": {"jurisdiction_id": "testville_9900100", "name": "Testville", "jurisdiction_type": "city",
                            "geoid": "9900100", "state_code": "ZZ"}}

    async def no_officials():
        return None

    monkeypatch.setattr(nh, "ensure_officials", no_officials)
    monkeypatch.setattr(nh, "get_db_pool", pool)
    monkeypatch.setattr(nh, "lookup", fake_lookup)
    if transport is None:
        monkeypatch.setattr(nh, "census_point", fake_point)
    app = FastAPI()
    app.include_router(nh.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.post(path, json=body)

    return asyncio.run(go())


def test_a_point_gives_what_is_within_a_mile_and_who_governs(monkeypatch) -> None:
    conn = Conn({"care_location": [row("c1", total=9)], "event_place_geocoded": [row("d1", day="2026-01-02")]})
    r = ask(monkeypatch, conn)
    body = r.json()
    assert r.headers["cache-control"] == "no-store"
    assert body["matched"] and body["scope"] == "mile" and body["radius_miles"] == 1.0
    assert body["block_group_geoid"] == "990010001001"
    assert body["block_geoid"] == "990010001001053" and body["tract_geoid"] == "99001000100"  # #5562
    assert body["governing"]["jurisdiction_id"] == "testville_9900100" and body["county"]["name"] == "Test County"
    assert body["counts"] == {"decision": 1, "data_center": 0, "health": 9, "food": 0, "shelter": 0, "jobs": 0}
    assert [(i["kind"], i["id"], i["distance_miles"]) for i in body["items"]] == [("decision", "d1", 0.2), ("health", "c1", 0.2)]
    assert "left out" in body["left_out"]
    # The point itself isn't sent back.
    assert str(LAT) not in r.text and str(LON) not in r.text


def test_a_reader_can_look_10_or_25_miles_out_and_no_further(monkeypatch) -> None:
    for miles in (1, 10, 25):
        conn = Conn()
        body = ask(monkeypatch, conn, {**POINT, "radius_miles": miles}).json()
        assert body["radius_miles"] == float(miles)
        asked = [args for sql, args in conn.calls if "miles <= $7" in sql]
        assert asked and {args[6] for args in asked} == {float(miles)}
        assert all(args[3] - args[2] == pytest.approx(2 * 1.02 * miles / nh.MILES_PER_DEGREE) for args in asked)
    assert ask(monkeypatch, Conn(), {**POINT, "radius_miles": 500}).status_code == 422


def test_the_block_is_named_by_its_streets_and_an_outage_costs_only_the_name(monkeypatch) -> None:  # #6098
    conn = Conn()
    assert ask(monkeypatch, conn).json()["area_name"] == "the Census block bounded by Oak St and Elm St (ZIP 99999)"
    assert (["990010001001053", "99001000100"],) in [args for _sql, args in conn.calls]
    r = ask(monkeypatch, Conn(broken=("zip_census_area",)))
    assert r.status_code == 200 and r.json()["area_name"] is None and r.json()["matched"]


def area(geoid: str, kind: str, name: str, at: float | None = 33.1) -> dict[str, Any]:
    return {"area_geoid": geoid, "area_kind": kind, "tract_geoid": geoid[:11], "area_name": name, "latitude": at, "longitude": at and -87.5}


def test_a_zip_gives_its_named_areas_with_their_named_blocks(monkeypatch) -> None:  # #6098
    conn = Conn({"zip_census_area": [
        area("99001000200", "tract", "Census tract 2", None),
        area("99001000100", "tract", "north Testville near Main St (ZIP 99999)"),
        area("990010001001053", "block", "the Census block along Oak St (ZIP 99999)"),
    ]})
    r = ask(monkeypatch, conn, {"zip": "99999"}, path="/api/near-home/areas")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    plain, north = r.json()["areas"]
    assert plain["blocks"] == [] and plain["latitude"] is None
    assert north["name"].startswith("north Testville") and [b["geoid"] for b in north["blocks"]] == ["990010001001053"]
    assert conn.calls[0][1] == ("99999",)


def test_a_zip_nobody_lives_in_has_no_areas_and_an_outage_is_a_503_without_the_zip(monkeypatch) -> None:  # #6098
    assert ask(monkeypatch, Conn(), {"zip": "99998"}, path="/api/near-home/areas").json() == {"matched": False, "zip": "99998", "areas": []}
    down = ask(monkeypatch, Conn(broken=("zip_census_area",)), {"zip": "99998"}, path="/api/near-home/areas")
    assert down.status_code == 503 and "99998" not in down.text
    for bad in ({"zip": "9999"}, {"zip": "99999", "address": ADDRESS}, {}):
        assert ask(monkeypatch, Conn(), bad, path="/api/near-home/areas").status_code == 422


def test_the_point_reaches_no_log_span_or_error(monkeypatch, caplog) -> None:
    """The real Census call, answered by a stand-in, with every log level on, and a table that fails with the point in its error."""
    spans = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(spans))
    monkeypatch.setattr(nh, "tracer", provider.get_tracer("t"))
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level=0)
    real = httpx.AsyncClient
    seen: list[str] = []

    def census(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.params["y"], request.url.params["x"]))
        return httpx.Response(200, json={"result": {"geographies": MATCH}})

    monkeypatch.setattr(gb.httpx, "AsyncClient", lambda **kw: real(**{"transport": httpx.MockTransport(census), **kw}))
    try:
        with caplog.at_level(logging.INFO):
            r = ask(monkeypatch, Conn(broken=("care_location",)), transport="census")
    finally:
        logger.remove(sink)
    assert r.status_code == 200 and seen == [(str(LAT), str(LON))]
    said = " ".join([*lines, *(rec.getMessage() for rec in caplog.records), *(s.to_json() for s in spans.get_finished_spans())])
    assert "near home: health could not be read" in said and "near_home.scope" in said
    for secret in (str(LAT), str(LON), "990010001001", "99001000100"):
        assert secret not in said


def test_a_decision_headline_is_masked_as_on_its_own_page(monkeypatch) -> None:
    rows = [row("d1", name="Variance approved for the home of 14 Zinnia Street"), row("d2", name="Appeal by Mary Johnson denied")]
    r = ask(monkeypatch, Conn({"event_place_geocoded": rows}))
    assert "14 Zinnia" not in r.text and "(address removed)" in r.text
    assert "Mary Johnson" not in r.text and "Mary J." in r.text


def test_a_kind_that_cannot_be_read_is_not_shown_as_none(monkeypatch) -> None:
    body = ask(monkeypatch, Conn({"job_resource": [row("j1")]}, broken=("care_location",))).json()
    assert body["unavailable"] == ["health"] and "health" not in body["counts"]
    assert body["counts"]["jobs"] == 1


def test_a_zip_is_never_called_within_a_mile(monkeypatch) -> None:
    conn = Conn({"care_location": [row("c1", miles=None)]})
    body = ask(monkeypatch, conn, body={"zip": "99999"}).json()
    assert body["matched"] and body["scope"] == "zip" and body["radius_miles"] is None
    assert body["items"][0]["distance_miles"] is None and "decision" not in body["counts"]
    assert body["block_geoid"] is None and body["tract_geoid"] is None
    assert all(args == ("99999",) for _, args in conn.calls)


def test_a_zip_or_a_point_nobody_knows_is_not_matched(monkeypatch) -> None:
    assert ask(monkeypatch, Conn(zip_known=False), body={"zip": "00000"}).json()["matched"] is False
    assert ask(monkeypatch, Conn(), match=None).json()["matched"] is False


def test_census_down_is_a_503_without_the_point(monkeypatch) -> None:
    r = ask(monkeypatch, Conn(), match=httpx.ConnectError(f"GET {LAT}"))
    assert r.status_code == 503 and str(LAT) not in r.text


@pytest.mark.parametrize(
    "body",
    [{}, {"address": ADDRESS}, {"zip": "99999", "address": ADDRESS}, {**POINT, "address": ADDRESS}, {"zip": "99999", **POINT},
     {"latitude": LAT}, {"zip": "99999-1234"}, {"zip": ADDRESS}],
)
def test_an_address_is_refused(monkeypatch, body) -> None:  # #4340
    conn = Conn()
    assert ask(monkeypatch, conn, body=body).status_code == 422 and not conn.calls


def test_a_get_with_the_point_in_its_url_is_not_offered() -> None:
    assert {m for route in nh.router.routes for m in route.methods} == {"POST"}


@pytest.mark.parametrize("sql_of", [nh.mile_sql, nh.zip_sql])
@pytest.mark.parametrize("kind", ["food", "shelter"])
def test_a_private_shelter_is_never_listed(sql_of, kind) -> None:
    assert "NOT h.location_withheld" in sql_of(kind)


@pytest.mark.parametrize("sql_of", [nh.mile_sql, nh.zip_sql])
def test_food_leaves_out_the_rows_that_are_hospices_and_dialysis_centers(sql_of) -> None:
    assert "(h.source <> 'feedam' OR h.website_url IS NOT NULL)" in sql_of("food")  # #4281


def test_only_exact_places_are_measured() -> None:
    assert "h.coordinate_precision IN ('exact', 'address')" in nh.mile_sql("data_center")
    decision = nh.mile_sql("decision")
    assert "'road'" not in decision and "'neighborhood'" not in decision and "'jurisdiction'" not in decision


@pytest.mark.parametrize(
    ("value", "link"),
    [("https://a.org/x", "https://a.org/x"), ("www.a.org/x", "https://www.a.org/x"), ("NOT AVAILABLE", None),
     ("javascript:alert(1)", None), (None, None)],
)
def test_links_are_web_addresses(value, link) -> None:
    assert nh.web_link(value) == link


def test_the_box_holds_the_circle() -> None:
    south, north, west, east = nh.box(LAT, LON, 1.0)
    assert north - LAT > 1 / 69.0 and LAT - south > 1 / 69.0
    assert (east - LON) * 69.17 * 0.8374 > 1 and (LON - west) * 69.17 * 0.8374 > 1


def test_look_ups_are_rate_limited_and_never_cached() -> None:
    from api.main import rate_limit_config, response_cache_config

    assert rate_limit_config.rule_for("/api/near-home") is not rate_limit_config.default
    assert not response_cache_config.matches("/api/near-home")


def test_decisions_are_newest_first_and_places_nearest_first() -> None:
    assert "ORDER BY day DESC NULLS LAST, miles" in nh.mile_sql("decision")
    assert "ORDER BY miles, name" in nh.mile_sql("food")


def test_the_names_officials_keep_are_read_beside_the_decisions_and_used_after(monkeypatch) -> None:  # #6054
    happened: list[str] = []

    async def go() -> nh.NearHome:
        asked = asyncio.Event()

        class Slow(Conn):
            async def fetch(self, sql: str, *args: Any) -> list[dict]:
                asked.set()
                return [row("d1")]

        class Pool:
            @asynccontextmanager
            async def acquire(self):
                yield Slow()

        async def pool():
            return Pool()

        async def officials():
            await asyncio.wait_for(asked.wait(), 2)  # never set when the query waits for the names
            happened.append("names read")

        monkeypatch.setattr(nh, "get_db_pool", pool)
        monkeypatch.setattr(nh, "ensure_officials", officials)
        monkeypatch.setattr(nh, "decision_name", lambda r: happened.append("name shown") or "Test decision")
        answer = nh.NearHome(matched=True)
        await nh.collect_around(answer, LAT, LON, 1.0, kinds=["decision"])
        return answer

    answer = asyncio.run(go())
    assert happened == ["names read", "name shown"]
    assert answer.counts == {"decision": 1} and [i.id for i in answer.items] == ["d1"]
