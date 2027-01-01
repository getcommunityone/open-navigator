"""Every JSON answer says a hidden address in words (#5560). Addresses, names and ids here are made up."""

from __future__ import annotations

from typing import Any

import pytest
from core_lib.privacy.home_area import Home
from core_lib.privacy.names import ADDRESS_MASK as M
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import JSONResponse, PlainTextResponse, StreamingResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from api import home_words
from api.home_words import HomeWordsMiddleware

A, B, C = "a" * 32, "b" * 32, "c" * 32
AREA = "the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave"
HOMES = {A: Home(AREA, called_home=True), B: Home(called_home=True)}


def _client(answer: Any, asked: list[set[str]] | None = None, path: str = "/api/x") -> TestClient:
    async def lookup(ids: set[str]) -> dict[str, Home]:
        if asked is not None:
            asked.append(ids)
        return {i: HOMES[i] for i in ids if i in HOMES}

    async def route(_request: Any) -> Any:
        return answer if not isinstance(answer, dict | list) else JSONResponse(answer, headers={"etag": '"old"'})

    return TestClient(Starlette(routes=[Route(path, route)], middleware=[Middleware(HomeWordsMiddleware, lookup=lookup)]))


def test_each_decision_gets_its_own_words_from_one_lookup() -> None:
    asked: list[set[str]] = []
    r = _client(
        {
            "items": [
                {"event_decision_id": A, "headline": f"Fence at {M} denied", "decision_statement": f"The fence at {M} was denied."},
                {"event_decision_id": B, "headline": f"Fence at {M} denied"},
                {"event_decision_id": C, "headline": f"Fence at {M} denied"},
                {"title": f"Fence at {M} denied", "url": f"/decisions/{A}?t=30"},
                {"title": f"Fence at {M} denied", "source_id": A},
                {"title": "Budget approved", "event_decision_id": "d" * 32},
            ]
        },
        asked,
    ).get("/api/x")
    items = r.json()["items"]
    assert items[0]["headline"] == f"Fence at a home in {AREA} denied"
    assert items[0]["decision_statement"] == f"The fence at a home in {AREA} was denied."
    assert items[1]["headline"] == "Fence at a home (address not shown) denied"
    assert items[2]["headline"] == "Fence at an address (not shown) denied"
    assert items[3]["title"] == items[4]["title"] == f"Fence at a home in {AREA} denied"
    assert items[5]["title"] == "Budget approved"
    assert asked == [{A, B, C}]
    assert int(r.headers["content-length"]) == len(r.content)
    assert "etag" not in r.headers  # it was made for the other words


def test_a_part_of_a_decision_uses_its_decision_and_another_record_does_not() -> None:
    r = _client(
        {
            "event_decision_id": A,
            "smart_brevity": {"bullets": [f"A fence at {M}"]},
            "related": [{"event_decision_id": C, "headline": f"Deck at {M}"}, {"id": 7, "title": f"Shed at {M}"}],
        }
    ).get("/api/x")
    body = r.json()
    assert body["smart_brevity"]["bullets"] == [f"A fence at a home in {AREA}"]
    # the area of one decision is never given to another record
    assert body["related"][0]["headline"] == "Deck at an address (not shown)"
    assert body["related"][1]["title"] == "Shed at an address (not shown)"


@pytest.mark.parametrize("field", sorted(home_words.QUOTE_FIELDS))
def test_a_quote_keeps_the_bracket_where_it_was_cut(field: str) -> None:
    asked: list[set[str]] = []
    said = f"I live at {M} and I ask you to vote."
    assert _client({"event_decision_id": A, field: said}, asked).get("/api/x").json()[field] == said
    assert asked == []


def test_no_private_name_stands_with_the_area_of_a_home() -> None:
    body = _client(
        {
            "items": [
                {
                    "event_decision_id": A,
                    "headline": f"Second floor approved at {M}",
                    "decision_statement": "The board approved a second floor for Pat E.",
                    "comments": [{"speaker": "Lee F.", "quote": "I am Lee F. and I live next door."}],
                    "vote": "Council Member Alex Thistlewood voted yes.",
                },
                {"event_decision_id": B, "headline": f"Fence for Pat E. at {M}"},
                {"event_decision_id": C, "headline": "Permit for Pat E."},
            ]
        }
    ).get("/api/x").json()["items"]
    assert body[0]["headline"] == f"Second floor approved at a home in {AREA}"
    assert body[0]["decision_statement"] == "The board approved a second floor for a person"
    assert body[0]["comments"] == [{"speaker": "A speaker", "quote": "I am [name] and I live next door."}]
    assert body[0]["vote"] == "Council Member Alex Thistlewood voted yes."
    # no area is given for these, so the name the record shows stays
    assert body[1]["headline"] == "Fence for Pat E. (address not shown)"
    assert body[2]["headline"] == "Permit for Pat E."


@pytest.mark.parametrize(
    "place",
    [
        {"location_is_approximate": True, "area_name": AREA},
        {"place": {"label": f"An address in {AREA}", "location_is_approximate": True}},
        {"place_label": f"An address in {AREA}"},
        {"place_label": f"A home in {AREA}"},
    ],
)
def test_no_private_name_stands_with_a_homes_pin_or_label(place: dict[str, Any]) -> None:
    pins = [
        {"event_decision_id": A, "headline": "Variance for Pat E. approved", **place},
        {"event_decision_id": C, "headline": "Variance for Pat E. approved", "place_label": "1 Test Plaza", "location_is_approximate": False},
    ]
    asked: list[set[str]] = []
    said = _client({"pins": pins}, asked).get("/api/x").json()["pins"]
    assert [p["headline"] for p in said] == ["Variance for a person approved", "Variance for Pat E. approved"]
    assert asked == []  # nothing is hidden in words, so nothing is looked up


def test_a_long_answer_gets_the_same_words() -> None:
    items = [{"event_decision_id": A, "headline": f"Fence at {M} denied", "note": "x" * 1000}] * 250
    r = _client({"items": items}).get("/api/x")
    assert len(r.content) > home_words._THREAD_BYTES
    assert {i["headline"] for i in r.json()["items"]} == {f"Fence at a home in {AREA} denied"}


def test_answers_without_the_mark_or_outside_the_api_pass_untouched() -> None:
    asked: list[set[str]] = []
    r = _client({"event_decision_id": A, "headline": "Budget approved"}, asked).get("/api/x")
    assert r.json()["headline"] == "Budget approved" and r.headers["etag"] == '"old"'
    assert _client({"headline": M}, asked, "/data/x").get("/data/x").json()["headline"] == M
    assert _client(PlainTextResponse(M), asked).get("/api/x").text == M
    assert asked == []


def test_a_json_answer_sent_in_parts_is_read_whole() -> None:
    async def parts() -> Any:
        yield b'{"event_decision_id":"' + A.encode() + b'","headline":"Deck at (address '
        yield b'removed) approved"}'

    r = _client(StreamingResponse(parts(), media_type="application/json")).get("/api/x")
    assert r.json()["headline"] == f"Deck at a home in {AREA} approved"


def test_without_the_database_the_address_stays_out(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_pool() -> Any:
        raise OSError("no database")

    monkeypatch.setattr("api.routes.search_postgres.get_db_pool", no_pool)

    async def route(_request: Any) -> Any:
        return JSONResponse({"event_decision_id": A, "headline": f"Fence at {M} denied"})

    app = Starlette(routes=[Route("/api/x", route)], middleware=[Middleware(HomeWordsMiddleware)])
    r = TestClient(app).get("/api/x")
    assert r.json()["headline"] == "Fence at an address (not shown) denied"
    assert r.headers["cache-control"] == "no-store"  # the next reader gets the area


def test_the_words_are_written_before_the_answer_is_cached() -> None:
    from core_lib.http.response_cache import ResponseCacheMiddleware

    from api.main import app

    order = [m.cls for m in app.user_middleware]  # outermost first
    assert order.index(ResponseCacheMiddleware) < order.index(HomeWordsMiddleware)


def test_a_read_area_is_kept_five_minutes_and_dropped_by_a_publish_5947(monkeypatch) -> None:
    """A rebuild that doesn't move the data version is seen too: an area withdrawn, or one found since."""
    import asyncio
    from contextlib import asynccontextmanager

    answers = {A: HOMES[A]}
    asked: list[set[str]] = []
    now = [1000.0]

    class Pool:
        @asynccontextmanager
        async def acquire(self):
            yield None

    async def pool() -> Pool:
        return Pool()

    async def load(_conn: Any, ids: set[str]) -> dict[str, Home]:
        asked.append(set(ids))
        return {i: answers[i] for i in ids if i in answers}

    monkeypatch.setattr("api.routes.search_postgres.get_db_pool", pool)
    monkeypatch.setattr(home_words, "load_homes", load)
    monkeypatch.setattr(home_words.time, "monotonic", lambda: now[0])
    home_words.clear_home_cache()

    def read() -> dict[str, Home]:
        return asyncio.run(home_words.read_homes({A, B}))

    assert read() == {A: HOMES[A]} and read() == {A: HOMES[A]} and asked == [{A, B}]
    answers.clear()
    answers[B] = HOMES[B]
    now[0] += home_words._HOME_CACHE_TTL_S + 1
    assert read() == {B: HOMES[B]} and len(asked) == 2
    answers.clear()
    assert home_words.clear_home_cache() == 2
    assert read() == {} and len(asked) == 3
    home_words.clear_home_cache()
