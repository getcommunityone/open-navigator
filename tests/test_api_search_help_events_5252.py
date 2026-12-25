"""Public help and events as /api/search types (#5252). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import asyncio
import re
from dataclasses import asdict
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.content_safety import UNSAFE_PG_PATTERN, is_unsafe, safe_sql
from api.routes import search, search_postgres
from api.routes import search_help_events as she
from api.routes.local_events import events_sql

HELP = {
    "resource_id": "r1", "name": "Sample Food Pantry", "resource_type": "food_pantry", "city": "Testville", "state_code": "AL",
    "phone": "555-0100", "website_url": None, "location_withheld": False, "address": "1 Main St", "jurisdiction_id": "t1",
    "source": "hsd", "source_url": "https://example.org", "attribution": "Sample directory",
    "last_updated_at": datetime(2026, 12, 1, tzinfo=UTC), "snippet": "Sample <mark>Food</mark> Pantry",
}  # fmt: skip
EVENT = {
    "local_event_id": "e1", "host_kind": "city", "host_name": "City of Testville", "title": "Farmers Market",
    "event_date": date(2027, 1, 9), "event_end_date": None, "start_time": "09:00", "location": "Town Square", "ticket_url": None,
    "source_url": "https://example.gov", "jurisdiction_id": "t1", "place_name": "Testville", "state_code": "AL", "snippet": "Farmers <mark>Market</mark>",
}  # fmt: skip


class _Conn:
    def __init__(self, help_rows=(), event_rows=(), n=0) -> None:
        self.help_rows, self.event_rows, self.n = list(help_rows), list(event_rows), n
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        if "to_regclass" in sql:
            return [(t, True) for t in params[0]]
        self.calls.append((sql, params))
        return self.help_rows if "homeless_resource" in sql else self.event_rows

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return self.n

    async def fetchrow(self, sql, *params):
        return {"name": "Homelessness", "keyword_stats": '["animal shelter", "food bank"]', "source": "curated"}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


@pytest.fixture(autouse=True)
def _clean():
    search._table_presence_cache.clear()
    search.search_cache.clear_search_cache()
    yield
    search._table_presence_cache.clear()
    search.search_cache.clear_search_cache()


def _get(monkeypatch, conn: _Conn, **params: Any) -> dict[str, Any]:
    async def pool():
        return conn

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    r = asyncio.run(go())
    assert r.status_code == 200, r.text
    return r.json()


# --- a private address ---------------------------------------------------------------------------------------------------


def test_a_private_address_is_never_matched_and_only_read_when_the_place_shows_it() -> None:
    sql, _ = she.help_sql("shelter", "AL", "Testville")
    assert re.findall(r"r\.address\b", sql) == ["r.address"]
    assert "CASE WHEN r.location_withheld IS FALSE THEN r.address END AS address" in sql
    for column in ("r.description", "latitude", "longitude", "r.zip", "where_inside"):
        assert column not in sql  # the directory's free text could name the street
    assert "address" not in she.HELP_TEXT


@pytest.mark.parametrize("withheld", [True, None])
def test_a_withheld_or_unknown_location_drops_an_address_even_if_a_row_carries_one(withheld) -> None:
    r = asdict(she.help_result({**HELP, "location_withheld": withheld, "address": "99 Secret Rd"}))
    assert r["metadata"]["location_withheld"] is True
    assert r["metadata"]["address"] is None
    assert "Secret" not in str(r)
    assert r["metadata"]["phone"] == "555-0100"


# --- content safety ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["Topless Revue", "XXX Night", "Adults Only Show", "Porn Star Karaoke", "Strip club opening", "Nude beach day"])
def test_unsafe_listings_are_recognised(text) -> None:
    assert is_unsafe("fine", text)


@pytest.mark.parametrize(
    "text", ["Domestic violence shelter", "Gore Family Park", "Unstripped pine hike", "Young Adult Book Club", "Essex Street Fair", "Comic strip art", None]
)
def test_ordinary_listings_are_kept(text) -> None:
    assert not is_unsafe(text)


def test_every_listing_query_leaves_unsafe_rows_out_of_the_list_and_the_count() -> None:
    for count_only in (False, True):
        assert safe_sql("r.name") in she.help_sql("x", count_only=count_only)[0]
        assert safe_sql("e.title", "e.host_name") in she.events_search_sql("x", count_only=count_only)[0]
    # The events page and the search count the same events.
    assert safe_sql("e.title", "e.host_name") in events_sql(jurisdiction_id=None, state="AL", kind=None, limit=5)[0]
    assert "'" not in UNSAFE_PG_PATTERN


# --- the SQL -------------------------------------------------------------------------------------------------------------


def test_words_and_topic_both_narrow_and_are_marked() -> None:
    sql, params = she.events_search_sql("market", "AL", topic_tsquery="(farmers <-> market)")
    assert sql.count("@@") == 2
    assert "StartSel=<mark>, StopSel=</mark>" in sql
    assert params[:2] == ["market", "(farmers <-> market)"]


def test_events_are_upcoming_once_each_and_soonest_first() -> None:
    sql, _ = she.events_search_sql(None, "AL")
    assert "coalesce(e.event_end_date, e.event_date) >= current_date" in sql
    assert "DISTINCT ON" in sql
    assert "ORDER BY rank DESC, event_date" in sql


def test_an_event_that_runs_for_days_is_in_a_range_it_overlaps() -> None:
    sql, params = she.events_search_sql(None, dates=(date(2027, 1, 5), date(2027, 1, 9)))
    assert "coalesce(e.event_end_date, e.event_date) >= $1::date" in sql
    assert "e.event_date <= $2::date" in sql
    assert params[:2] == [date(2027, 1, 5), date(2027, 1, 9)]


@pytest.mark.parametrize("fn", [she.help_sql, she.events_search_sql])
def test_the_count_has_no_limit(fn) -> None:
    sql, _ = fn("x", "AL", "Testville", count_only=True)
    assert "count(*)" in sql and "LIMIT" not in sql


# --- the route -----------------------------------------------------------------------------------------------------------


def test_the_route_returns_both_types_with_their_counts(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([HELP], [EVENT], n=7), q="food 5252", types="public_help,events", state="AL")
    assert [r["title"] for r in body["results"]["public_help"]] == ["Sample Food Pantry"]
    assert [r["title"] for r in body["results"]["events"]] == ["Farmers Market"]
    assert body["type_totals"]["public_help"] == body["type_totals"]["events"] == 7
    # We hold no page for one listing, so nothing pretends to be one.
    assert body["results"]["events"][0]["url"] is None
    assert body["results"]["events"][0]["metadata"]["date"] == "2027-01-09"


def test_a_topic_narrows_both_types(monkeypatch) -> None:
    conn = _Conn([HELP], [EVENT], n=1)
    body = _get(monkeypatch, conn, topic_id=100018, types="public_help,events", state="AL")
    assert set(body["filters"]["types"]) == {"public_help", "events"}
    assert conn.calls and all("(animal <-> shelter)" in str(params) for _, params in conn.calls)


def test_a_date_range_keeps_events_and_leaves_out_help(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn([HELP], [EVENT], n=1), types="public_help,events", state="AL", date_from="2027-01-01")
    assert body["filters"]["types"] == ["events"]


def test_a_failure_is_unavailable_never_zero(monkeypatch) -> None:
    class Down(_Conn):
        async def fetch(self, sql, *params):
            if "to_regclass" in sql:
                return [(t, True) for t in params[0]]
            raise RuntimeError("down")

        async def fetchval(self, sql, *params):
            raise RuntimeError("down")

    body = _get(monkeypatch, Down(), types="public_help,events", state="AL")
    assert "public_help" not in body["type_totals"] and "events" not in body["type_totals"]
