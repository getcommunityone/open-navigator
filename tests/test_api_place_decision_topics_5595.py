"""A town's decisions by topic (#5595): ``GET /api/places/{id}/decision-topics`` and the list each count opens.

The DB layer is a stand-in that keeps a handful of made-up rows and applies the filters the SQL asks for, so one test can
hold a count against the total of the list behind it. Every place, headline and result here is invented.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.decision_topics import DECISION_TOPICS
from api.routes import decision_browse, local_finance, place_decision_topics

TOWN, COUNTY = "testville_0100001", "testville_01001"


class _Row(dict[str, Any]):
    """A row whose other columns are NULL."""

    def __missing__(self, _key: str) -> None:
        return None


def _d(n: int, theme: str | None, place: str = TOWN, meeting: int = 1, outcome: str | None = "Approved") -> _Row:
    return _Row(
        event_decision_id=f"d{n}", title=f"Test item {n}", primary_theme=theme, jurisdiction_id=place,
        meeting_id=meeting, outcome=outcome, state_code="AL", jurisdiction_name="Testville",
    )  # fmt: skip


ROWS = [
    _d(1, "Zoning and Land Use"),
    _d(2, "Land Use & Zoning", meeting=2),
    _d(3, "Housing", meeting=2),
    _d(4, "Public Works"),
    _d(5, "Public Works", meeting=3),
    _d(6, "Something new"),
    _d(7, None),
    _d(8, "Public Safety", place=COUNTY),
]


class _Conn:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows, self.calls = rows, []

    def _kept(self, sql: str, params: tuple[Any, ...]) -> list[dict[str, Any]]:
        """The rows the WHERE clause leaves: it reads the clause's own placeholders, so a dropped filter shows."""
        kept = self.rows
        if m := re.search(r"jurisdiction_id = \$(\d+)", sql):
            kept = [r for r in kept if r["jurisdiction_id"] == params[int(m[1]) - 1]]
        if m := re.search(r"primary_theme = ANY\(\$(\d+)::text\[\]\)", sql):
            kept = [r for r in kept if r["primary_theme"] in params[int(m[1]) - 1]]
        return kept

    async def fetchval(self, sql: str, *params: Any) -> int:
        self.calls.append((sql, params))
        kept = self._kept(sql, params)
        return len({r["meeting_id"] for r in kept}) if "DISTINCT meeting_id" in sql else len(kept)

    async def fetch(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        self.calls.append((sql, params))
        if "SELECT DISTINCT primary_theme" in sql:
            return [{"primary_theme": t} for t in {r["primary_theme"] for r in self.rows} if t]
        kept = self._kept(sql, params)
        if "GROUP BY primary_theme" in sql:
            themes = dict.fromkeys(r["primary_theme"] for r in kept)
            return [{"primary_theme": t, "decisions": sum(r["primary_theme"] == t for r in kept)} for t in themes]
        return kept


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
    conn = _Conn(ROWS)

    async def pool() -> _Pool:
        return _Pool(conn)

    async def no_type(_conn: Any) -> bool:
        return False

    async def no_officials() -> None:
        return None

    for route in (place_decision_topics, decision_browse, local_finance):
        monkeypatch.setattr(route, "get_db_pool", pool)
    monkeypatch.setattr(decision_browse, "meeting_type_available", no_type)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", no_officials)
    app = FastAPI()
    for route in (place_decision_topics, decision_browse):
        app.include_router(route.router, prefix="/api")
    app.include_router(local_finance.router)

    def _get(path: str, **params: Any) -> httpx.Response:
        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(f"/api{path}", params=params)

        return asyncio.run(go())

    _get.conn = conn
    return _get


def test_counts_one_place_by_topic_largest_first(get):
    body = get(f"/places/{TOWN}/decision-topics").json()
    assert body == {
        "jurisdiction_id": TOWN,
        "total": 7,  # the two that fit no topic are in the total, and the county's is not
        "meetings": 3,
        "topics": [
            {"slug": "housing-and-zoning", "label": "Housing and zoning", "decisions": 3},
            {"slug": "public-works-and-utilities", "label": "Public works and utilities", "decisions": 2},
        ],
    }


def test_each_count_is_the_total_of_the_list_it_opens(get):
    body = get(f"/places/{TOWN}/decision-topics").json()
    for topic in body["topics"]:
        listed = get("/decisions", jurisdiction_id=TOWN, topic=topic["slug"], sort="recent").json()
        assert listed["pagination"]["total"] == len(listed["items"]) == topic["decisions"]
    everything = get("/decisions", jurisdiction_id=TOWN, sort="recent").json()
    assert everything["pagination"]["total"] == body["total"]


def test_every_topic_a_count_can_name_is_one_the_list_takes(get):
    for topic in DECISION_TOPICS:
        assert get("/decisions", jurisdiction_id=TOWN, topic=topic.slug, sort="recent").status_code == 200


def test_a_place_with_none_read_has_zeros_and_no_topics(get):
    assert get("/places/emptyville_0100002/decision-topics").json() == {
        "jurisdiction_id": "emptyville_0100002", "total": 0, "meetings": 0, "topics": [],
    }  # fmt: skip


def test_a_bad_id_or_topic_is_refused_before_the_database(get):
    assert get("/places/Not%20an%20id!/decision-topics").status_code == 422
    assert get("/decisions", jurisdiction_id="Not an id!").status_code == 422
    assert get("/decisions", topic="nope").status_code == 422
    assert get.conn.calls == []


def test_an_id_beats_a_place_name(get):
    """A city and its county can share a name, so the id alone decides."""
    got = get("/decisions", jurisdiction_id=COUNTY, state="GA", city="Elsewhere", sort="recent").json()
    assert [i["headline"] for i in got["items"]] == ["Test item 8"]
    where = next(s for s, _ in get.conn.calls if s.startswith("SELECT COUNT"))
    assert "state_code =" not in where and "ILIKE" not in where


def test_the_result_is_served_and_cleaned_like_the_headline(get, monkeypatch):
    monkeypatch.setattr(get.conn, "rows", [
        _d(1, "Housing", outcome="  Approved with conditions "),
        _d(2, "Housing", outcome="Demolition of 123 Example Street ordered"),
        _d(3, "Housing", outcome=" "),
    ])  # fmt: skip
    results = [i["outcome"] for i in get("/decisions", jurisdiction_id=TOWN, sort="recent").json()["items"]]
    assert results[0] == "Approved with conditions"
    assert "123 Example" not in results[1] and "ordered" in results[1]
    assert results[2] is None


def test_a_topic_says_what_each_decision_was_about(get, monkeypatch):
    """A decision's title may not show why it is under a topic, so its summary comes with it, cleaned the same way."""
    asked = []
    fetch = get.conn.fetch

    async def spy(sql: str, *params: Any) -> Any:
        asked.append(sql)
        return await fetch(sql, *params)

    monkeypatch.setattr(get.conn, "fetch", spy)
    slug = get(f"/places/{TOWN}/decision-topics").json()["topics"][0]["slug"]
    get("/decisions", jurisdiction_id=TOWN, topic=slug, sort="recent")
    assert "ii.summary AS snippet" in asked[-1]
    get("/decisions", jurisdiction_id=TOWN, sort="recent")
    assert "ii.summary AS snippet" not in asked[-1]


def test_a_lens_card_cleans_its_result_like_its_headline():
    from api.privacy_redaction import DECISION_CARD_FIELDS, redact_response
    from api.routes import lenses

    card = lenses.LensCard(headline="Test item", stats=[], jurisdiction="Testville", outcome="Demolition of 123 Example Street ordered")
    answer = lenses.LensesResponse(lenses=[lenses.Lens(id="a", label="A", placeholder=False, cards=[card])], activity=[], window="all")
    served = asyncio.run(redact_response(answer, DECISION_CARD_FIELDS)).lenses[0].cards[0].outcome
    assert "123 Example" not in served and "ordered" in served


# ---- what one government spends, by its exact id --------------------------------------------------------------------


def _finance(gov_type: str) -> dict[str, Any]:
    return {
        "jurisdiction_finance_id": "f1", "jurisdiction_name": "Testville", "gov_type": gov_type, "state_code": "AL",
        "state": "Alabama", "fiscal_year": 2023, "population": 1, "total_taxes": 10, "property_tax": 1, "sales_tax": 2,
        "other_taxes": 7, "taxes_per_capita": 10.0, "total_expenditure": 100, "direct_expenditure": 90,
    }  # fmt: skip


def test_spending_by_id_is_that_government_or_nothing(get, monkeypatch):
    asked: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(sql: str, *params: Any) -> dict[str, Any] | None:
        asked.append((sql, params))
        return _finance("city") if params[0] == TOWN else None

    async def categories(_sql: str, *_params: Any) -> list[dict[str, Any]]:
        return []

    monkeypatch.setattr(get.conn, "fetchrow", fetchrow, raising=False)
    monkeypatch.setattr(get.conn, "fetch", categories)
    own = get("/local-finance", state="AL", jurisdiction_id=TOWN)
    assert own.status_code == 200
    assert (own.json()["level"], own.json()["matched"], own.json()["fiscal_year"]) == ("city", True, "2023")
    # The county shares the name. With no row under its own id it gets a 404: not the city's figures, nor the state's.
    assert get("/local-finance", state="AL", jurisdiction_id=COUNTY, city="Testville").status_code == 404
    assert [p[0] for _, p in asked] == [TOWN, COUNTY]
    assert all("WHERE jurisdiction_id = $1" in sql for sql, _ in asked)
    assert get("/local-finance", state="AL", jurisdiction_id="Not an id!").status_code == 422
