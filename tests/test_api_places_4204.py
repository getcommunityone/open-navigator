"""Your town pages (#4204): the place lookup, the exact place filter, and the budget lens they read.

The DB layer is mocked; names and figures are test stand-ins, not warehouse values.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.place_scope import clean_place_id, place_meeting_ids_sql
from api.routes import lenses, meeting_browse, money_flow, places

CITY = {
    "jurisdiction_id": "testville_0100001", "name": "Testville", "jurisdiction_type": "city", "state_code": "AL",
    "state": "Alabama", "county_name": None, "geoid": "0100001",
}


class _Conn:
    def __init__(self, place: dict[str, Any] | None = None, counties: list[dict[str, Any]] | None = None) -> None:
        self.place = place
        self.counties = counties or []
        self.city_of_same_name = False
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        return self.place

    async def fetch(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        return self.counties

    async def fetchval(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        return self.city_of_same_name


class _Pool:
    def __init__(self, conn: _Conn) -> None:
        self.conn = conn

    def acquire(self) -> _Pool:
        return self

    async def __aenter__(self) -> _Conn:
        return self.conn

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def get(monkeypatch):
    def _get(module: Any, conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool() -> _Pool:
            return _Pool(conn)

        monkeypatch.setattr(module, "get_db_pool", pool)
        app = FastAPI()
        prefix = "" if module.router.prefix.startswith("/api") else "/api"
        app.include_router(module.router, prefix=prefix)

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.get(path, params=params)

        return asyncio.run(call())

    return _get


def test_lookup_needs_an_id_or_a_state_and_city(get) -> None:
    for params in ({}, {"state": "AL"}, {"city": "Testville"}, {"state": "Alabama", "city": "Testville"}):
        assert get(places, _Conn(CITY), "/api/places/lookup", params).status_code == 422
    assert get(places, _Conn(CITY), "/api/places/lookup", {"jurisdiction_id": "a; drop"}).status_code == 422


def test_lookup_names_the_place_and_its_one_county(get) -> None:
    conn = _Conn(CITY, [{"county_name": "Test County", "county_fips": "01001"}])
    body = get(places, conn, "/api/places/lookup", {"jurisdiction_id": " testville_0100001 "}).json()
    assert conn.calls[0][1] == ("testville_0100001",)
    assert (body["name"], body["county_name"], body["county_geoid"]) == ("Testville", "Test County", "01001")


def test_lookup_names_no_county_for_a_city_in_two(get) -> None:
    conn = _Conn(CITY, [{"county_name": "A County", "county_fips": "01001"}, {"county_name": "B County", "county_fips": "01003"}])
    body = get(places, conn, "/api/places/lookup", {"state": "al", "city": "Testville"}).json()
    assert conn.calls[0][1] == ("AL", "Testville")
    assert body["county_name"] is None and body["county_geoid"] is None


def test_lookup_says_when_a_town_shares_its_name_with_a_city(get) -> None:
    for kind, city_exists, expected in (("town", True, True), ("town", False, False), ("city", True, False)):
        conn = _Conn({**CITY, "jurisdiction_type": kind})
        conn.city_of_same_name = city_exists
        body = get(places, conn, "/api/places/lookup", {"jurisdiction_id": "testville_0100001"}).json()
        assert body["shares_city_name"] is expected, (kind, city_exists)


def test_lookup_404_when_nothing_matches(get) -> None:
    assert get(places, _Conn(None), "/api/places/lookup", {"jurisdiction_id": "nope"}).status_code == 404


def test_a_bad_id_is_refused_everywhere(get) -> None:
    for module, path in ((meeting_browse, "/api/meetings"), (lenses, "/api/lenses"), (money_flow, "/api/money-flow")):
        assert get(module, _Conn(CITY), path, {"jurisdiction_id": "a b;"}).status_code == 422, path


def test_money_flow_404_for_a_place_we_do_not_have(get) -> None:
    assert get(money_flow, _Conn(None), "/api/money-flow", {"jurisdiction_id": "nope"}).status_code == 404


def test_clean_place_id() -> None:
    assert clean_place_id("  ") is None and clean_place_id(None) is None
    with pytest.raises(ValueError):
        clean_place_id("x' OR 1=1")


def test_lens_scope_by_id_replaces_the_name_match() -> None:
    sql, params = lenses._build_scope("AL", "Testville", None, None, "testville_0100001")
    assert "jurisdiction_id = $1" in sql and "ILIKE" not in sql
    assert params == ["testville_0100001"]


def test_meeting_scope_by_id_replaces_the_name_match() -> None:
    subquery = place_meeting_ids_sql("$1")
    assert "meeting_body_type" in subquery
    assert "item_interestingness" in subquery
    assert "meeting_internet_archive" in subquery
    assert "pia.youtube_video_id = pm.video_id" in subquery
    assert "pia.jurisdiction_id = $1" in subquery
    clauses, params = meeting_browse._scope_filters("mb", "AL", "Testville", None, jurisdiction_id="testville_0100001")
    assert clauses == [f"mb.event_meeting_id IN ({subquery})"]
    assert params == ["testville_0100001"]
    clauses, _ = meeting_browse._scope_filters("r", "AL", "Testville", None, jurisdiction_id="testville_0100001")
    assert clauses == ["r.jurisdiction_id = $1"]


class _BudgetConn:
    """Answers the shared local_finance queries only when they get all the arguments their SQL names."""

    def __init__(self, own: bool = True) -> None:
        self.own = own

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        wanted = max(n for n in range(1, 6) if f"${n}" in sql)
        if len(params) != wanted:
            raise TypeError(f"the server expects {wanted} arguments for this query, {len(params)} were passed")
        row = {"population": 100, "direct_expenditure": 1, "state": "Alabama"}
        if sql == money_flow._OWN_BUDGET_SQL:
            assert params == ("testville_0100001",)
            return {**row, "jurisdiction_name": "Testville", "jurisdiction_finance_id": "own"} if self.own else None
        if sql == money_flow._CITY_SQL:
            return {**row, "jurisdiction_name": "Testville", "jurisdiction_finance_id": "city"}
        if sql == money_flow._STATE_SQL:
            return {**row, "jurisdiction_name": "Alabama", "jurisdiction_finance_id": "state"}
        return None


@pytest.fixture
def budget(monkeypatch):
    async def cats(_conn: Any, finance_id: str) -> list[dict[str, Any]]:
        return {
            "own": [{"category": "Education", "amount": 900}],
            "city": [{"category": "Education", "amount": 1800}, {"category": "Parks", "amount": 500}],
            "state": [{"category": "Education", "amount": 200000}],
        }[finance_id]

    monkeypatch.setattr(money_flow, "_fetch_categories", cats)


def _budget_lens(conn: Any, **over: Any) -> Any:
    args = {"state_code": "AL", "city": "Testville", "county": None, **over}
    return asyncio.run(money_flow._government(conn, **args))


def test_budget_queries_get_every_argument_they_take(budget) -> None:
    """#3910 added a fiscal year to these queries and the lens went blank."""
    lens = _budget_lens(_BudgetConn())
    assert not lens.placeholder and lens.count_label == "2 layers of government"


def test_a_budget_category_is_labelled_with_every_governments_share(budget) -> None:
    labels = {n.name: n.value_label for n in _budget_lens(_BudgetConn()).nodes if n.value_label}
    assert labels == {"Education": "$2,018/yr", "Parks": "$5/yr"}


def test_a_places_own_budget_is_matched_by_id_not_by_name(budget) -> None:
    lens = _budget_lens(_BudgetConn(), own_place_id="testville_0100001")
    assert [n.value_label for n in lens.nodes if n.value_label] == ["$2,009/yr"]
    county = _budget_lens(_BudgetConn(), city=None, county="Testville", own_place_id="testville_0100001")
    assert [n.value_label for n in county.nodes if n.value_label] == ["$2,009/yr"]
    # A city of the same name has a budget; this place does not, so nothing is shown for it.
    assert _budget_lens(_BudgetConn(own=False), own_place_id="testville_0100001").placeholder


def test_a_towns_nonprofit_lens_never_falls_back_to_the_state() -> None:
    class _Never:
        async def fetch(self, *_a: Any, **_k: Any) -> Any:
            raise AssertionError("asked for a wider place")

    lens = asyncio.run(
        money_flow._economy(_Never(), state_code="AL", city=None, scope_label="Test County, AL", own_grain_only=True)
    )
    assert lens.placeholder and lens.links == []


class _NickConn(_Conn):
    """#4212: answers the nickname query with an approved nickname, or with nothing."""

    def __init__(self, nickname: dict[str, Any] | None) -> None:
        super().__init__(CITY)
        self.nickname = nickname

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        if sql == places.NICKNAME_SQL:
            self.calls.append((sql, params))
            return self.nickname
        return await super().fetchrow(sql, *params)


def test_lookup_carries_the_approved_nickname_and_its_source(get) -> None:
    conn = _NickConn({"nickname": "T-Town", "source_url": "https://www.wikidata.org/wiki/Q1"})
    body = get(places, conn, "/api/places/lookup", {"jurisdiction_id": "testville_0100001"}).json()
    assert (body["nickname"], body["nickname_source_url"]) == ("T-Town", "https://www.wikidata.org/wiki/Q1")
    assert (places.NICKNAME_SQL, ("testville_0100001",)) in conn.calls


def test_lookup_has_no_nickname_when_none_is_approved(get) -> None:
    body = get(places, _NickConn(None), "/api/places/lookup", {"jurisdiction_id": "testville_0100001"}).json()
    assert body["nickname"] is None and body["nickname_source_url"] is None
