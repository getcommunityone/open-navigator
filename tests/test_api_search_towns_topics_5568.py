"""#5568: a place search ranks whole names first, finds a name still being typed and a ZIP's places; a topic search
starts with the site's own topics; and a kind's count is the count of the list it opens.

The DB layer is mocked: the rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api import search_cache, search_topics
from api.routes import search, zip_lookup
from api.routes import search_postgres as sp

NO_FILTERS = (None, None, ["city", "town", "county"], None, None, None, None, False)


@pytest.fixture(autouse=True)
def _no_kept_answers(monkeypatch):
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    search_cache.clear_search_cache()
    yield
    search_cache.clear_search_cache()


def _get(params: dict[str, Any]) -> dict[str, Any]:
    app = FastAPI()
    app.include_router(search.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/search", params=params)

    res = asyncio.run(go())
    assert res.status_code == 200, res.text
    return res.json()


# --- places ---------------------------------------------------------------------------------------------------------

def test_a_whole_name_beats_a_name_that_only_holds_the_words() -> None:
    (place,), params = sp._jurisdiction_branches("Springfield", *NO_FILTERS)
    assert f"THEN {sp.WHOLE_NAME_SCORE} WHEN" in place
    assert f"THEN {sp.NAME_START_SCORE} ELSE ts_rank(" in place
    assert params[0] == "Springfield"


def test_a_name_being_typed_matches_by_its_start_and_leaves_out_census_areas() -> None:
    (place,), params = sp._jurisdiction_branches("tusca", *NO_FILTERS, name_starts=True)
    assert params[0] == "tusca" and params[1].startswith("tusc:*") and params[2] == "tusca:*"
    assert "starts_with(" in place and f"NOT {sp._NOT_ITS_OWN_PLACE}" in place
    assert "place_nickname" not in place


def test_a_state_after_a_comma_narrows_a_name_being_typed() -> None:
    (place,), params = sp._jurisdiction_branches("Auburn, a", *NO_FILTERS, name_starts=True)
    assert params[0] == "Auburn" and "a" in params
    assert "starts_with(lower(state_code)" in place


@pytest.mark.parametrize("typed", ["of", "%", "'", ",", ", al"])
def test_nothing_to_look_up_finds_no_place(typed: str) -> None:
    assert sp._jurisdiction_branches(typed, *NO_FILTERS, name_starts=True) == ([], [])


@pytest.mark.parametrize("typed,word", [("St. Lou", "lou"), ("the dal", "dal"), ("o'fal", "fal"), ("winston-s", "winston")])
def test_the_longest_word_is_looked_up(typed: str, word: str) -> None:
    assert sp.name_start_word(typed) == word


def test_the_word_looked_up_can_never_carry_query_syntax() -> None:
    assert sp.name_start_word("a'b:*&|!(cde)") == "cde"


@pytest.mark.parametrize("typed,word", [("Saint L", "st"), ("mt vern", "mount"), ("ft w", "fort")])
def test_a_short_form_is_looked_up_the_way_places_are_listed(typed: str, word: str) -> None:
    assert sp.name_start_word(typed) == word


def test_a_name_typed_without_its_accents_is_still_looked_up() -> None:
    assert "caño:*" in sp.name_start_prefixes("canon").split(" | ")
    assert "cano:*" in sp.name_start_prefixes("cañon").split(" | ")
    assert sp.name_start_prefixes("wxyz") == "wxyz:*"


@pytest.mark.parametrize("typed,read", [
    ("Nashville TN", ("Nashville", "TN")), ("nashville, tennessee", ("nashville", "TN")),
    ("Port Washington", ("Port", "WA")), ("Nashville", None), ("Tennessee", None), ("", None), (None, None),
])
def test_a_state_typed_after_the_name(typed, read) -> None:
    assert sp.name_and_state(typed) == read


def test_both_readings_of_a_name_ending_in_a_state_are_looked_for() -> None:
    """"Port Washington" is a place in New York; "Nashville TN" is the Nashville in Tennessee."""
    (place,), params = sp._jurisdiction_branches("Nashville TN", *NO_FILTERS, name_starts=True)
    assert params[0] == "Nashville TN" and params[3:5] == ["Nashville", "TN"]
    assert "OR (state_code = $5 AND starts_with(" in place


def test_a_merged_city_counts_as_its_everyday_name_and_a_county_keeps_its_hyphen() -> None:
    """"Nashville (Metro Nashville and Davidson County)" came after five small Nashvilles, so it was never offered."""
    (place,), _ = sp._jurisdiction_branches("Nashville", *NO_FILTERS)
    assert f"lower({sp._EVERYDAY_NAME})" in place
    assert "jurisdiction_type IN ('city', 'town')" in sp._EVERYDAY_NAME


@pytest.mark.parametrize("typed,listed", [
    ("O’Fallon", "O'Fallon"), ("canon city", "Cañon City"), ("Saint Louis", "St. Louis"), ("ft worth", "Fort Worth"),
    ("Mt. Vernon", "Mount Vernon"), ("winston salem", "Winston-Salem"),
])
def test_a_name_is_compared_in_plain_letters(typed: str, listed: str) -> None:
    """The comparison is SQL, so it is worked out here with the same tables the SQL is built from."""
    def plain(name: str) -> str:
        table = {ord(c): (sp._NAME_TO[i] if i < len(sp._NAME_TO) else None) for i, c in enumerate(sp._NAME_FROM)}
        out = " " + name.lower().translate(table)
        for short, long in sp._SHORT_FORMS.items():
            out = out.replace(f" {short} ", f" {long} ")
        return out

    assert plain(typed) == plain(listed)
    sql = sp._plain_name_sql("x")
    assert sp._NAME_FROM.replace("'", "''") in sql and all(f"' {s} ', ' {t} '" in sql for s, t in sp._SHORT_FORMS.items())


def test_a_long_grant_purpose_is_cut_round_the_words_that_matched() -> None:
    purpose = "A first part about something else. " * 12 + "Water used by data centers. " + "A last part. " * 20
    cut = sp.passage_around(purpose, "data centers")
    assert "data centers" in cut and len(cut) <= 203 and cut.startswith("...") and cut.endswith("...")
    assert sp.passage_around(purpose, "nothing here").startswith("A first part")
    assert sp.passage_around("Short.", "data") == "Short."


def test_a_zip_replaces_the_words_and_keeps_its_order() -> None:
    (place,), params = sp._jurisdiction_branches("35401", *NO_FILTERS, place_ids=["town_1", "county_1"])
    assert params[0] == ["town_1", "county_1"]
    assert "jurisdiction_id = ANY($1::text[])" in place and "array_position($1::text[]" in place
    assert "35401" not in params and "plainto_tsquery" not in place


OVERLAP = [
    {"zcta": "00001", "layer": "place", "jurisdiction_id": "a", "name": "Aton", "jurisdiction_type": "city", "state_code": "AL", "population_share": 0.6},
    {"zcta": "00001", "layer": "place", "jurisdiction_id": "b", "name": "Beville", "jurisdiction_type": "city", "state_code": "AL", "population_share": 0.4},
    {"zcta": "00001", "layer": "county", "jurisdiction_id": "c", "name": "C County", "jurisdiction_type": "county", "state_code": "AL", "population_share": 1.0},
    {"zcta": "00001", "layer": "place", "jurisdiction_id": "x", "name": None, "jurisdiction_type": None, "state_code": None, "population_share": 0.1},
]


@pytest.mark.parametrize("rows,ids", [(OVERLAP, ["a", "b", "c"]), ([], []), (None, [])])
def test_a_zip_finds_every_place_it_covers_and_an_unknown_one_finds_none(monkeypatch, rows, ids) -> None:
    async def overlap(_z):
        return rows

    monkeypatch.setattr(zip_lookup, "_fetch_overlap", overlap)
    assert asyncio.run(zip_lookup.zip_place_ids("00001")) == ids


def test_the_zip_goes_to_the_list_and_to_its_count(monkeypatch) -> None:
    seen: list[dict[str, Any]] = []

    async def ids(z):
        assert z == "35401"
        return ["town_1"]

    async def rows(*a, **k):
        seen.append(k)
        return []

    async def count(**k):
        seen.append(k)
        return 1

    monkeypatch.setattr(search, "zip_place_ids", ids)
    monkeypatch.setattr(sp, "search_jurisdictions_pg", rows)
    monkeypatch.setattr(search, "count_jurisdictions", count)
    _get({"types": "jurisdictions", "q": "35401-1234"})
    assert len(seen) == 2
    assert all(k["place_ids"] == ["town_1"] and k["zip_code"] == "35401" for k in seen)


# --- topics ---------------------------------------------------------------------------------------------------------

def test_a_topic_is_found_by_its_name_and_by_what_it_covers() -> None:
    assert [m.slug for m in search_topics.matching_topics("data center")] == ["data-centers"]
    (rentals,) = search_topics.matching_topics("Airbnb")
    assert rentals.slug == "short-term-rentals" and rentals.evidence == "Covers <mark>airbnb</mark>"


def test_a_passing_mention_or_no_words_finds_no_topic() -> None:
    for words in ("school", "public", "the", "", None):
        assert search_topics.matching_topics(words) == []


class _Conn:
    """Answers the event-topic leg with ``held`` rows and its count."""

    def __init__(self, held: int) -> None:
        self.held = held
        self.asked: list[tuple[int, int]] = []

    async def fetch(self, _sql, *params):
        limit, offset = params[-2:]
        self.asked.append((limit, offset))
        return [_event(i) for i in range(offset, min(self.held, offset + limit))]

    async def fetchval(self, _sql, *_params):
        return self.held

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


def _event(i: int) -> dict[str, Any]:
    return {
        "event_topic_id": f"t{i}", "analysis_id": 100 + i, "decision_id": None, "primary_theme": f"Theme {i}", "headline": "h",
        "jurisdiction_name": "Testville", "jurisdiction_type": "city", "state_code": "AL", "state": "Alabama", "city": None,
        "c1_event_id": None, "extracted_at": None, "has_decision": True,
    }


@pytest.fixture
def conn(monkeypatch) -> _Conn:
    c = _Conn(held=5)

    async def pool():
        return c

    monkeypatch.setattr(sp, "get_db_pool", pool)
    return c


def test_our_topic_leads_and_the_count_is_the_list(conn) -> None:
    rows = asyncio.run(sp.search_topics_pg("data centers", limit=50))
    assert rows[0].url == "/stories/data-centers" and rows[0].metadata == {"topic_slug": "data-centers"}
    assert len(rows) == 6 == asyncio.run(search.count_topics(query="data centers"))


def test_pages_of_topics_neither_repeat_nor_skip(conn) -> None:
    pages = [asyncio.run(sp.search_topics_pg("data centers", limit=2, offset=o)) for o in (0, 2, 4)]
    assert [r.title for p in pages for r in p] == ["Data centers", "Theme 0", "Theme 1", "Theme 2", "Theme 3", "Theme 4"]


def test_a_named_topic_filter_shows_no_other_topic(conn) -> None:
    assert sp.own_topic_results("data centers", topic_tsquery="flock") == []


# --- the count beside a kind and the list it opens ------------------------------------------------------------------

KINDS = [
    "leaders", "meetings", "documents", "meeting_documents", "bills", "topics", "decisions", "grants", "grant_opportunities",
    "news", "newsletters", "public_help", "events", "questions", "causes", "jurisdictions", "organizations",
]


def test_the_count_beside_every_kind_is_asked_for_exactly_as_its_list_asks(monkeypatch) -> None:
    """Every count answers with a number made from what it was asked. If the row of kinds and a kind's own list ever ask
    for different things (a filter one of them drops), the two numbers differ here."""
    def number(name: str):
        async def count(*a, **k):
            asked = sum(ord(c) * (i + 1) for i, c in enumerate(repr((name, a, sorted(k.items())))))
            return {"selected": asked % 90 + 1, "nonprofit": 1} if name == "count_organization_types" else asked
        return count

    async def no_rows(*_a, **_k):
        return []

    for name in [n for n in dir(search) if n.startswith("count_")]:
        monkeypatch.setattr(search, name, number(name))
    for module in (search.search_postgres, search.search_help_events):
        for name in [n for n in dir(module) if n.startswith("search_") and n.endswith("_pg")]:
            monkeypatch.setattr(module, name, no_rows)

    asked = {"q": "water", "state": "AL", "date_from": "2026-01-01", "date_to": "2026-12-01"}
    for filters in (asked, {k: asked[k] for k in ("q", "state")}):
        beside = _get({**filters, "types": ",".join(KINDS), "facets": "org_type", "limit": 1, "counts_only": "true"})["type_totals"]
        assert beside, "no kind was counted"
        for kind, count in beside.items():
            facets = {"facets": "org_type"} if kind == "organizations" else {}
            opened = _get({**filters, "types": kind, "limit": 20, "page": 1, **facets})["type_totals"]
            assert opened[kind] == count, kind
    assert set(beside) == set(KINDS)


@pytest.mark.parametrize("found,total", [(120, None), (7, 7)])
def test_a_late_organization_count_is_left_out_unless_the_whole_list_came_back(monkeypatch, found, total) -> None:
    """A list of 20 fetches 120 rows. With thousands of matches and a late count, "120" stood beside the chip's own number."""
    calls = []

    async def rows(*_a, **_k):
        return [sp.SearchResult(result_type="organization", title=f"Org {i}", subtitle="", description="", url="/x", score=1.0, metadata={})
                for i in range(found)]

    async def late(**_k):
        calls.append(1)
        return None

    monkeypatch.setattr(sp, "search_organizations_pg", rows)
    monkeypatch.setattr(search, "count_organization_types", late)
    asked = {"q": "water", "types": "organizations", "facets": "org_type", "limit": 20}
    body = _get(asked)
    assert body["type_totals"].get("organizations") == total
    assert len(body["results"]["organizations"]) == min(found, 20)
    _get(asked)
    assert len(calls) == 2, "an answer without its count was kept"


# --- telling two towns of one name apart -----------------------------------------------------------------------------

def _place_rows(*rows: tuple[str, str]):
    class Conn:
        async def fetch(self, sql, ids):
            column = "county_name" if "jurisdiction_county_crosswalk" in sql else "display_name"
            return [{"geoid": g, column: name} for g, name in rows if g in ids]

    return Conn()


def test_a_township_and_a_city_say_which_county_they_are_in() -> None:
    conn = _place_rows(("01001", "Sample County"), ("0100001", "Other County"))
    assert asyncio.run(sp._place_counties(conn, ["0100100002", "0100001", "0199999", "0109900002"])) == {
        "0100100002": "Sample County",
        "0100001": "Other County",
    }


def test_a_city_comes_before_the_township_around_it_and_a_town_keeps_its_own_size() -> None:
    """Illinois has 457 cities smaller than the township of their own name: five suggestions showed only the township."""
    duckdb = pytest.importorskip("duckdb")
    places = [
        ("Sample", "town", "IL", 3400, 0), ("Sample", "city", "IL", 3000, 0), ("Sample", "city", "GA", 4900, 0),
        ("Sample", "town", "NY", 9000, 0), ("Sample", "city", "NY", 500, 0), ("Sample", "town", "KS", 700, 0),
    ]
    con = duckdb.connect()
    con.execute("CREATE TABLE r (name TEXT, type TEXT, state_code TEXT, population BIGINT, area_rank INT)")
    con.executemany("INSERT INTO r VALUES (?, ?, ?, ?, ?)", places)
    order = con.execute(f"SELECT type, state_code FROM r ORDER BY {sp._SIZE_AMONG_NAMESAKES} DESC NULLS LAST").fetchall()
    assert order == [("town", "NY"), ("city", "GA"), ("city", "IL"), ("town", "IL"), ("town", "KS"), ("city", "NY")]


def test_a_city_with_more_people_than_the_county_named_for_it_is_not_put_in_that_county() -> None:
    """The crosswalk names one county a city: New York read "City in Kings County"."""
    asked = []

    class Conn:
        async def fetch(self, sql, *_a):
            asked.append(sql)
            return []

    asyncio.run(sp._place_counties(Conn(), ["0100001"]))
    assert "p.population > c.population" in asked[0]


def test_a_place_is_still_found_when_its_county_cannot_be_read() -> None:
    class Down:
        async def fetch(self, *_a):
            raise RuntimeError("no such table")

    assert asyncio.run(sp._place_counties(Down(), ["0100100002"])) == {}
