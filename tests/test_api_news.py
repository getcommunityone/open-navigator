"""GET /api/news (#1834): the name gate, the topic-word marking, the route and the empty result."""
from __future__ import annotations

import asyncio
import time
from datetime import UTC, datetime
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

import api.privacy_redaction as pr
from api.routes import news as news_routes


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None, tracked: bool | None = None):
        self.rows = rows or []
        self.error = error
        #: What the topic-coverage probe answers; by default, tracked when there are rows.
        self.tracked = bool(self.rows) if tracked is None else tracked
        self.calls: list[tuple[str, tuple[Any, ...]]] = []
        #: What place_local_news_check answers (#5673): when the place's news sites were last read.
        self.checked: datetime | None = None
        self.checked_error: Exception | None = None

    async def fetch(self, sql: str, *params: Any):
        if "FROM jurisdictions" in sql:  # the gate's city and town names (#3251): none in these route tests
            return []
        if "FROM stg_jev__public_safety_news" in sql:
            return getattr(self, "rationale_rows", [])
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        if sql is news_routes.TOPIC_TRACKED_SQL:
            self.calls.append((sql, params))
            return self.tracked
        if sql is news_routes.COUNTY_ID_SQL:
            self.calls.append((sql, params))
            return getattr(self, "county", None)
        if sql is news_routes.NEWS_CHECKED_SQL:
            self.calls.append((sql, params))
            if self.checked_error:
                raise self.checked_error
            return self.checked
        return datetime(2026, 12, 3, tzinfo=UTC) if self.rows else None


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture(autouse=True)
def _officials(monkeypatch):
    """One loaded roster: Bob Jones is an official of Tuscaloosa, AL. No database is read."""

    async def noop():
        return None

    monkeypatch.setattr(news_routes, "ensure_officials", noop)
    monkeypatch.setattr(
        pr, "_cache", {"at": 1.0, "ok": True, "by_place": {"AL|tuscaloosa": frozenset({"bob jones"})}, "by_state": {}}
    )


def _get(monkeypatch, conn: _Conn, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(news_routes, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(news_routes.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/news", params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "news_story_id": "s1", "news_item_id": "n1", "topic_slug": "data-centers", "title": "Council delays data center vote",
        "match_text": "data center", "url": "https://news.example/a", "publisher": "Example Times",
        "story_at": datetime(2026, 12, 1, tzinfo=UTC), "state_code": "AL", "jurisdiction_name": "Tuscaloosa",
    }
    base.update(kw)
    return base


def test_headline_naming_a_private_person_is_withheld():
    kept, withheld = news_routes.apply_gates([_row(title="Police arrest John Smith after data center protest")])
    assert kept == [] and withheld == 1


def test_headline_naming_an_official_is_kept():
    kept, withheld = news_routes.apply_gates([_row(title="Council member Bob Jones questions data center plan")])
    assert [r["news_item_id"] for r in kept] == ["n1"] and withheld == 0


def test_the_same_name_is_private_in_another_place():
    kept, _ = news_routes.apply_gates(
        [_row(title="Bob Jones sues city over data center", jurisdiction_name="Mobile")]
    )
    assert kept == []


def test_duplicate_headlines_collapse():
    kept, _ = news_routes.apply_gates([_row(news_item_id="a"), _row(news_item_id="b", url="https://x.example/b")])
    assert [r["news_item_id"] for r in kept] == ["a"]


def test_sql_reads_the_gated_mart_and_scopes_by_topic_state_city():
    sql, params = news_routes.build_news_query("data-centers", "AL", "Tuscaloosa")
    assert "FROM news_story" in sql and params[0] == "data-centers" and params[1] == "AL" and params[2]
    assert params[3] == news_routes.CANDIDATE_CAP


def test_sql_scopes_to_one_government_by_id():
    """#4219: a town's page asks for that government only, never every place of the same name."""
    sql, params = news_routes.build_news_query(None, None, None, "leavenworth_20103")
    assert "s.jurisdiction_id = $5::text" in sql and params[4] == "leavenworth_20103"
    plain, plain_params = news_routes.build_news_query(None, None, None)
    assert "$5" not in plain and len(plain_params) == 4


def test_sql_and_route_filter_by_topics_and_return_topic_slug(monkeypatch):
    """#5009: comma-separated topics filter public-safety news, and each item carries its topic_slug."""
    sql, params = news_routes.build_news_query(None, None, None, "tuscaloosa_0177256", ["fire-and-ems", "police-staffing"])
    assert "s.jurisdiction_id = $5::text" in sql and params[4] == "tuscaloosa_0177256"
    assert "s.topic_slug = ANY($6::text[])" in sql and params[5] == ["fire-and-ems", "police-staffing"]

    conn = _Conn([_row(topic_slug="police-staffing", title="City council approves police budget increase", match_text="police budget")])
    conn.rationale_rows = [
        {
            "news_item_id": "n1",
            "topic_confidence": 0.91,
            "is_serious_public_safety_p": 0.22,
            "is_policy_or_budget_p": 0.96,
            "severity_score": 1.1,
        }
    ]
    r = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256", "topics": "police-staffing, fire-and-ems, police-staffing"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["topic_slug"] == "police-staffing"
    assert body["items"][0]["topic_confidence"] == 0.91
    assert body["items"][0]["is_policy_or_budget_p"] == 0.96
    assert body["items"][0]["severity_score"] == 1.1
    assert body["topic_tracked"] is None
    assert any(p[-1] == ["fire-and-ems", "police-staffing"] for _, p in conn.calls)


def test_a_bad_place_id_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn([]), {"jurisdiction_id": "x' OR 1=1"}).status_code == 422


def test_mark_title_wraps_the_topic_word_and_drops_foreign_markup():
    assert news_routes.mark_title("Data Center vote <mark>set</mark>", "Data Center") == "<mark>Data Center</mark> vote set"
    assert news_routes.mark_title("A title", None) == "A title"


def test_route_returns_marked_items_and_total(monkeypatch):
    rows = [_row(), _row(news_item_id="n2", title="Arrest of Mary Ann Smith at data center site", url="https://x/b")]
    r = _get(monkeypatch, _Conn(rows), {"topic": "data-centers", "state": "al", "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["title_marked"] == "Council delays <mark>data center</mark> vote"
    assert body["items"][0]["publisher"] == "Example Times"
    assert body["checked_through"].startswith("2026-12-03")


def test_limit_trims_but_total_counts_every_served_story(monkeypatch):
    rows = [_row(news_item_id=f"n{i}", title=f"Council hears data center item {i}") for i in range(4)]
    body = _get(monkeypatch, _Conn(rows), {"limit": 2}).json()
    assert len(body["items"]) == 2 and body["total"] == 4


def test_pasted_story_is_served_as_a_headline_search(monkeypatch):
    """#3199: a pasted story has no feed item; its link is a search for the headline and says so."""
    row = _row(
        news_story_id="p1", news_item_id=None, url="https://www.google.com/search?q=%22Council+delays%22",
        url_kind="search", source="paste", story_at_precision="about",
    )
    item = _get(monkeypatch, _Conn([row]), {"topic": "data-centers", "state": "AL"}).json()["items"][0]
    assert item["news_story_id"] == "p1" and item["news_item_id"] is None
    assert (item["url_kind"], item["source"], item["story_at_precision"]) == ("search", "paste", "about")


def test_feed_story_defaults_to_an_article_link(monkeypatch):
    item = _get(monkeypatch, _Conn([_row()]), {}).json()["items"][0]
    assert item["url_kind"] == "article"


def test_empty_result(monkeypatch):
    body = _get(monkeypatch, _Conn([]), {"topic": "data-centers"}).json()
    assert body == {"items": [], "total": 0, "checked_through": None, "checked_at": None, "topic_tracked": False}


def test_topic_with_news_elsewhere_is_tracked_even_when_this_place_has_none(monkeypatch):
    """#2674: 0 stories in Alabama, but the topic has stories elsewhere, so 0 means none here, not untracked."""
    conn = _Conn([], tracked=True)
    body = _get(monkeypatch, conn, {"topic": "Jobs-and-Workforce", "state": "AL"}).json()
    assert body["total"] == 0 and body["topic_tracked"] is True
    assert (news_routes.TOPIC_TRACKED_SQL, ("jobs-and-workforce",)) in conn.calls


def test_no_topic_asked_has_no_coverage_flag(monkeypatch):
    conn = _Conn([_row()])
    body = _get(monkeypatch, conn, {}).json()
    assert body["topic_tracked"] is None
    assert all(sql is not news_routes.TOPIC_TRACKED_SQL for sql, _ in conn.calls)


def test_missing_relation_is_an_empty_result(monkeypatch):
    body = _get(monkeypatch, _Conn(error=asyncpg.exceptions.UndefinedTableError("news_story"))).json()
    assert body["items"] == [] and body["total"] == 0 and body["topic_tracked"] is None


def test_limit_above_fifty_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn([]), {"limit": 51}).status_code == 422


# --- the headline gate's second layer (#1834): same rules as the dbt macro news_gate. Placeholder names only. ---
from pathlib import Path

from core_lib.privacy import news_gate

_SEEDS = Path(__file__).resolve().parents[1] / "dbt_project" / "seeds"


@pytest.mark.parametrize(
    "title",
    [
        "Brandon Testsurname Arrested After Data Center Vote",
        "Local Man John Testsurname Charged After Data Center Meeting",
        "BRANDON TESTSURNAME SPEAKS AGAINST DATA CENTER REZONING",
        "Testsurname arrested after data center vote",
        "Oluwaseun Testsurname arrested after data center vote",
        "Mary-Jane Testsurname speaks against data center rezoning",
        "J. Testsurname speaks against data center rezoning",
        "John A. Testsurname sues council over data center",
        "Teen Jaden arrested after data center protest",
        "Brandon Testsurname speaks against data center rezoning",
    ],
)
def test_review_examples_are_withheld(title):
    assert not news_routes.passes_name_gate(title, "AL", "Mobile")


@pytest.mark.parametrize(
    "title",
    [
        "Duluth could set new data center regulations",
        "Providence City Council passes license plate reader ban, Smiley vows veto",
        "Tulsa City Council extends data center moratorium",
        "U.S. cities weigh data center limits as the council will vote",
    ],
)
def test_ordinary_local_government_headlines_pass(title):
    assert news_routes.passes_name_gate(title, "AL", "Mobile")


def test_an_official_in_title_case_is_kept_only_for_their_own_place():
    title = "Council Member Bob Jones Questions Data Center Plan"
    assert news_routes.passes_name_gate(title, "AL", "Tuscaloosa")
    assert not news_routes.passes_name_gate(title, "AL", "Mobile")


def test_school_topic_and_bad_url_rows_are_withheld():
    kept, withheld = news_routes.apply_gates(
        [_row(topic_slug="school-safety"), _row(news_item_id="b", title="Another data center vote", url="javascript:x")]
    )
    assert kept == [] and withheld == 2


def test_word_lists_match_the_dbt_seeds():
    import csv
    import re

    with (_SEEDS / "news_withhold_terms.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert {r["term"] for r in rows if r["case_sensitive"] == "false"} == set(news_gate.WITHHOLD_TERMS)
    assert {r["term"] for r in rows if r["case_sensitive"] == "true"} == set(news_gate.WITHHOLD_TERMS_CASE_SENSITIVE)
    ordinary = (_SEEDS / "news_given_name_ordinary_words.csv").read_text(encoding="utf-8").split()[1:]
    assert set(ordinary) == set(news_gate.ORDINARY_WORDS)
    phrases = (_SEEDS / "news_non_person_names.csv").read_text(encoding="utf-8").splitlines()[1:]
    assert len(phrases) == len(set(phrases)) and set(phrases) == set(news_gate.NON_PERSON_PHRASES)
    assert all(re.fullmatch(r"[a-z]+( [a-z]+)*", p) for p in phrases)  # safe to join into a regex in both layers
    names = (_SEEDS / "news_given_names.csv").read_text(encoding="utf-8").split()[1:]
    assert set(names) == set(news_gate.given_names())


@pytest.mark.parametrize("title", ["Walker County approves data center", "Marion County Commission delays data center vote"])
def test_a_given_name_in_a_county_name_passes_when_the_state_is_known(title):
    assert news_routes.passes_name_gate(title, "AL", "Tuscaloosa")
    assert news_gate.headline_withheld(title, state_code="AL") is None


@pytest.mark.parametrize("title", ["Metro Animal Shelter Reopens Christmas Eve", "City Offices Close on New Year's Eve", "City offices close on New Year’s Eve", "New Years Eve road closures"])
def test_a_holiday_is_not_a_person_5928(title):
    assert news_gate.headline_withheld(title, state_code="AL") is None


@pytest.mark.parametrize("title", ["Eve Example speaks at council", "John King reopens the shelter on Christmas Eve", "Council's Eve Example resigns"])
def test_a_person_beside_a_holiday_is_still_withheld_5928(title):
    assert news_gate.headline_withheld(title, state_code="AL") == "name"


def test_a_person_with_a_place_surname_is_still_withheld():
    assert not news_routes.passes_name_gate("John Walker arrested after data center vote", "AL", "Tuscaloosa")
    assert news_gate.headline_withheld("John Walker speaks against data center rezoning", state_code="AL") == "name"


def test_a_county_name_gets_no_exception_when_the_state_is_unknown():
    assert news_gate.headline_withheld("Walker County approves data center", state_code=None) == "name"
    assert not news_routes.passes_name_gate("Walker County approves data center", None, None)


_MS_PLACES = frozenset({"jackson", "marion", "mount vernon"})


@pytest.mark.parametrize(
    "title",
    ["Jackson council approves data center", "Data center plan heads to City of Jackson planning vote", "Marion mayor backs data center",
     "Mount Vernon school board tables 2029-30 calendar", "Mount Vernon zoning adjustment board to consider garage"],
)
def test_a_city_name_in_a_place_phrase_passes_when_the_state_is_known(title):
    assert news_gate.headline_withheld(title, state_code="MS", place_names=_MS_PLACES) is None


@pytest.mark.parametrize("title", ["Jackson Smith speaks at council", "Jackson Smith arrested", "Jackson Smith approves data center", "Jackson School teacher speaks at council", "Neighbors gather in Jackson Smith's yard"])
def test_a_person_with_a_city_surname_is_still_withheld(title):
    assert news_gate.headline_withheld(title, state_code="MS", place_names=_MS_PLACES) is not None


def test_a_city_name_gets_no_exception_when_the_state_is_unknown_or_the_name_is_not_a_place():
    assert news_gate.headline_withheld("Jackson council approves data center", state_code=None, place_names=_MS_PLACES) == "name"
    assert news_gate.headline_withheld("Jackson council approves data center", state_code="MS", place_names=frozenset({"tupelo"})) == "name"
    assert news_gate.headline_withheld("Jackson council approves data center", state_code="MS") == "name"


def test_the_api_uses_the_cached_place_names_of_the_state():
    news_routes._place_names_cache["MS"] = (time.monotonic(), _MS_PLACES)
    try:
        assert news_routes.passes_name_gate("Jackson council approves data center", "MS", "Jackson")
        assert not news_routes.passes_name_gate("Jackson Smith speaks at council", "MS", "Jackson")
        assert not news_routes.passes_name_gate("Jackson council approves data center", None, None)
    finally:
        news_routes._place_names_cache.pop("MS", None)


@pytest.mark.parametrize(
    "title",
    [
        "Tuscaloosa OKs $5.8 Million Tax Incentive for Massive Rural King",
        "Charter School Asks Tuscaloosa for the Old Benjamin Barnes YMCA",
    ],
)
def test_a_reviewed_business_or_building_name_passes(title):
    assert news_gate.headline_withheld(title, state_code="AL") is None
    assert news_routes.passes_name_gate(title, "AL", "Tuscaloosa")


@pytest.mark.parametrize(
    "title",
    [
        "Rural King manager John King arrested",
        "John King speaks against the Rural King tax incentive",
        "King says Rural King should pay",
        "Benjamin Barnes speaks at council",
        "Benjamin speaks about the Old Benjamin Barnes YMCA",
    ],
)
def test_a_person_beside_a_reviewed_phrase_is_still_withheld(title):
    assert news_gate.headline_withheld(title, state_code="AL") is not None
    assert not news_routes.passes_name_gate(title, "AL", "Tuscaloosa")


# ---- a place's own news-site stories from the Internet Archive (#4916) ----


class _LocalConn(_Conn):
    """news_story answers ``rows``; place_local_news answers ``local`` (or raises ``local_error``)."""

    def __init__(self, rows=None, local=None, local_error: Exception | None = None):
        super().__init__(rows)
        self.local = local or []
        self.local_error = local_error

    async def fetch(self, sql: str, *params: Any):
        if "FROM place_local_news" in sql:
            self.calls.append((sql, params))
            if self.local_error:
                raise self.local_error
            return self.local
        return await super().fetch(sql, *params)


def _local(**kw) -> dict[str, Any]:
    base = _row(
        news_story_id="l1", news_item_id="i1", topic_slug="local-news", title="City Council delays budget vote",
        match_text="City Council", url="https://patch.com/alabama/tuscaloosa/council-delays-budget-vote",
        url_kind="article", source="ia_local_news", publisher="Tuscaloosa, AL Patch",
        story_at=datetime(2026, 12, 15, tzinfo=UTC), story_at_precision="about",
        archive_url="https://web.archive.org/web/20261215101010/https://patch.com/alabama/tuscaloosa",
    )
    base.update(kw)
    return base


def test_local_news_query_is_place_scoped_and_four_weeks_back():
    assert news_routes.build_local_news_query(None, None, None) is None  # never national
    sql, params = news_routes.build_local_news_query("AL", None, "tuscaloosa_0177256")
    assert "FROM place_local_news" in sql and "ELSE $4::int END" in sql
    assert "l.jurisdiction_id = $6::text" in sql
    assert params == ["AL", None, news_routes.CANDIDATE_CAP, 28, 365, "tuscaloosa_0177256"]


def test_a_place_without_a_topic_gets_its_news_site_stories_newest_first(monkeypatch):
    conn = _LocalConn([_row(story_at=datetime(2026, 12, 1, tzinfo=UTC))], [_local()])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert [i["news_story_id"] for i in body["items"]] == ["l1", "s1"]
    local = body["items"][0]
    assert local["source"] == "ia_local_news" and local["publisher"] == "Tuscaloosa, AL Patch"
    assert local["title_marked"] == "<mark>City Council</mark> delays budget vote"
    assert local["archive_url"].startswith("https://web.archive.org/web/")
    assert body["items"][1]["archive_url"] is None


CITY, COUNTY = "tuscaloosa_0177256", "tuscaloosa_01125"


def test_a_towns_news_holds_its_countys_stories_marked_with_the_county_5937(monkeypatch):
    county = {"jurisdiction_id": COUNTY, "jurisdiction_name": "Tuscaloosa County"}
    conn = _LocalConn([], [
        _local(news_story_id="c1", title="Tuscaloosa County Provides Warm Shelter", story_at=datetime(2026, 12, 22, tzinfo=UTC), **county),
        _local(news_story_id="c2", title="City Council delays budget vote!", story_at=datetime(2026, 12, 21, tzinfo=UTC), **county),
        _local(jurisdiction_id=CITY),
    ])
    conn.county = COUNTY
    body = _get(monkeypatch, conn, {"jurisdiction_id": CITY, "include_county": "true"}).json()
    # c2 is the town's own headline held for the county too: it shows once, as the town's.
    assert [(i["news_story_id"], i["county_name"]) for i in body["items"]] == [("c1", "Tuscaloosa County"), ("l1", None)]
    assert body["total"] == 2
    scopes = [params for sql, params in conn.calls if "FROM news_story s" in sql or "FROM place_local_news l" in sql]
    assert len(scopes) == 2 and all([CITY, COUNTY] in params for params in scopes)


def test_a_place_with_no_known_county_or_no_ask_for_it_is_that_government_alone_5937(monkeypatch):
    for asked in ({}, {"include_county": "true"}):  # with the ask, the county is simply unknown
        conn = _LocalConn([], [_local(jurisdiction_id=CITY)])
        body = _get(monkeypatch, conn, {"jurisdiction_id": CITY, **asked}).json()
        assert [i["county_name"] for i in body["items"]] == [None]
        assert any(sql is news_routes.COUNTY_ID_SQL for sql, _ in conn.calls) is bool(asked)
        assert any(CITY in params and "l.jurisdiction_id = $6::text" in sql for sql, params in conn.calls)


def test_a_topic_request_reads_no_news_site_stories(monkeypatch):
    conn = _LocalConn([_row()], [_local()])
    body = _get(monkeypatch, conn, {"topic": "data-centers", "jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert [i["news_story_id"] for i in body["items"]] == ["s1"]
    assert all("place_local_news" not in sql for sql, _ in conn.calls)


def test_a_topics_request_asks_for_local_stories_of_those_topics_only(monkeypatch):
    """#5690: ``topics`` narrows the place's own local stories too."""
    conn = _LocalConn([_row()], [_local()])
    _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256", "topics": "zoning,public-safety"})
    [(sql, params)] = [c for c in conn.calls if "FROM place_local_news l" in c[0]]
    assert "t.topic_slug = ANY($7::text[])" in sql and params[6] == ["public-safety", "zoning"]
    conn = _LocalConn([_row()], [_local()])
    _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"})
    [(sql, params)] = [c for c in conn.calls if "FROM place_local_news l" in c[0]]
    assert "topic_slug = ANY" not in sql and len(params) == 6


def test_news_site_stories_pass_the_same_name_gate(monkeypatch):
    conn = _LocalConn([], [_local(title="Mary Ann Smith joins city council race")])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert body["items"] == [] and body["total"] == 0


def test_an_unpublished_place_local_news_still_serves_the_other_stories(monkeypatch):
    conn = _LocalConn([_row()], local_error=asyncpg.exceptions.UndefinedTableError("place_local_news"))
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert [i["news_story_id"] for i in body["items"]] == ["s1"]


# --- #5673: stories from the paper's own feed, and when we last checked ------------------------------------------


def _feed_story(**kw) -> dict[str, Any]:
    base = {
        "news_story_id": "f1", "news_item_id": "i9", "title": "City Council approves rezoning",
        "url": "https://tuscaloosathread.com/council-approves-rezoning", "source": "outlet_rss",
        "publisher": "Tuscaloosa Thread", "story_at_precision": "exact", "archive_url": None,
        "story_at": datetime(2026, 12, 30, tzinfo=UTC),
    }
    base.update(kw)
    return _local(**base)


def test_local_news_sql_names_the_feed_as_the_source_when_there_is_no_saved_copy():
    sql, _ = news_routes.build_local_news_query("AL", None, "tuscaloosa_0177256")
    assert "WHEN l.archive_url IS NULL THEN 'outlet_rss' ELSE 'ia_local_news' END AS source" in sql


def test_a_story_added_by_hand_stays_a_year_and_says_so():
    sql, params = news_routes.build_local_news_query("AL", None, "mountain_brook_0151696")
    assert "CASE WHEN l.site_key = 'place_pick' THEN 'place_pick'" in sql
    assert "CASE WHEN l.site_key = 'place_pick' THEN $5::int ELSE $4::int END" in sql
    assert params[3:5] == [news_routes.LOCAL_NEWS_DAYS, news_routes.PLACE_PICK_DAYS] == [28, 365]


def test_a_story_added_by_hand_passes_the_name_gate_too(monkeypatch):
    video = "https://www.youtube.com/watch?v=iiHbWNFFQmI"
    conn = _LocalConn([], [
        _feed_story(news_story_id="p1", source="place_pick", url=video, publisher="CBS 42",
                    state_code="AL", jurisdiction_name="Mountain Brook",
                    title="City of Mountain Brook to stop streaming public meetings"),
        _feed_story(news_story_id="p2", source="place_pick", title="Mary Ann Smith asks city council for rezoning"),
    ])
    monkeypatch.setitem(news_routes._place_names_cache, "AL", (time.monotonic(), frozenset({"mountain brook"})))
    body = _get(monkeypatch, conn, {"jurisdiction_id": "mountain_brook_0151696"}).json()
    assert [(i["news_story_id"], i["source"], i["url"]) for i in body["items"]] == [("p1", "place_pick", video)]


def test_a_feed_story_is_served_with_no_archive_copy(monkeypatch):
    conn = _LocalConn([], [_feed_story()])
    item = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()["items"][0]
    assert item["source"] == "outlet_rss" and item["archive_url"] is None
    assert item["url"] == "https://tuscaloosathread.com/council-approves-rezoning"


def test_a_feed_headline_naming_a_private_person_is_left_out(monkeypatch):
    conn = _LocalConn([], [_feed_story(title="Mary Ann Smith asks city council for rezoning"), _feed_story(
        news_story_id="f2", url="https://tuscaloosathread.com/budget", title="City Council delays budget vote")])
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert [i["news_story_id"] for i in body["items"]] == ["f2"] and body["total"] == 1


def test_a_place_request_says_when_its_news_sites_were_last_read(monkeypatch):
    conn = _LocalConn([], [_feed_story()])
    conn.checked = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert datetime.fromisoformat(body["checked_at"]) == conn.checked
    assert (news_routes.NEWS_CHECKED_SQL, ("tuscaloosa_0177256",)) in conn.calls


def test_a_place_with_no_story_still_says_when_it_was_checked(monkeypatch):
    conn = _LocalConn([], [])
    conn.checked = datetime(2026, 12, 30, 10, 0, tzinfo=UTC)
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert body["items"] == [] and body["checked_at"]


@pytest.mark.parametrize(
    "params",
    [
        {"state": "AL"},
        {"jurisdiction_id": "tuscaloosa_0177256", "topic": "data-centers"},
        {"jurisdiction_id": "tuscaloosa_0177256", "topics": "guns,fire-and-ems"},
    ],
)
def test_checked_at_is_only_for_a_places_own_news(monkeypatch, params):
    conn = _LocalConn([_row()], [])
    conn.checked = datetime(2026, 12, 30, tzinfo=UTC)
    assert _get(monkeypatch, conn, params).json()["checked_at"] is None
    assert all(sql is not news_routes.NEWS_CHECKED_SQL for sql, _ in conn.calls)


def test_checked_at_is_null_where_the_table_is_not_published(monkeypatch):
    conn = _LocalConn([_row()], [])
    conn.checked_error = asyncpg.exceptions.UndefinedTableError("place_local_news_check")
    body = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256"}).json()
    assert body["checked_at"] is None and [i["news_story_id"] for i in body["items"]] == ["s1"]


# --- #5298: the story page runs the same gates as the list -------------------------------------------------------


class _DetailConn(_Conn):
    """``fetchrow`` answers the story query with ``story`` and the local-news query with ``local``."""

    def __init__(self, story=None, local=None):
        super().__init__()
        self.story = story
        self.local = local

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if sql is news_routes._NEWS_DETAIL_FROM_STORY_SQL:
            return self.story
        if sql is news_routes._NEWS_DETAIL_FROM_LOCAL_SQL:
            return self.local
        raise AssertionError(f"unexpected query: {sql[:60]}")


def _detail_row(**kw) -> dict[str, Any]:
    base = _row(**kw)
    base.setdefault("url_kind", "article")
    base.setdefault("archive_url", None)
    base.setdefault("author", None)
    base.setdefault("source", "feed")
    base.setdefault("story_at_precision", "day")
    base.setdefault("jurisdiction_id", "tuscaloosa_0177256")
    return base


def _get_detail(monkeypatch, conn: _DetailConn, story_id: str = "s1") -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(news_routes, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(news_routes.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/news/{story_id}")

    return asyncio.run(go())


def test_detail_serves_a_story_the_list_would_serve(monkeypatch):
    r = _get_detail(monkeypatch, _DetailConn(story=_detail_row()))
    assert r.status_code == 200
    assert r.json()["title"] == "Council delays data center vote"


def test_detail_withholds_a_news_story_that_fails_the_name_gate(monkeypatch):
    """#5298: a headline naming a private person is 404 on /news/:id too, not only left out of the list."""
    row = _detail_row(title="Arrest of Mary Ann Smith at data center site")
    assert news_routes.apply_gates([row])[0] == []  # the list withholds it
    r = _get_detail(monkeypatch, _DetailConn(story=row))
    assert r.status_code == 404


def test_detail_withholds_a_local_news_story_that_fails_the_gates(monkeypatch):
    """#5298: the same holds for a story from a place's own news site (place_local_news)."""
    row = _detail_row(news_story_id="l1", topic_slug="local-news", title="Arrest of Mary Ann Smith downtown")
    r = _get_detail(monkeypatch, _DetailConn(story=None, local=row), "l1")
    assert r.status_code == 404


@pytest.mark.parametrize(
    "kw",
    [{"topic_slug": "school-board"}, {"url": "javascript:alert(1)"}],
    ids=["school-topic", "non-http-link"],
)
def test_detail_withholds_school_topics_and_non_http_links(monkeypatch, kw):
    row = _detail_row(**kw)
    assert news_routes.apply_gates([row])[0] == []
    assert _get_detail(monkeypatch, _DetailConn(story=row)).status_code == 404


# --- #5309: the story page still serves news_story rows without place_local_news ----------------------------------


class _NoLocalDetailConn(_Conn):
    """Raises UndefinedTableError for any query that names ``place_local_news``."""

    def __init__(self, story=None, missing_news_story: bool = False):
        super().__init__()
        self.story = story
        self.missing_news_story = missing_news_story

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if "place_local_news" in sql:
            raise asyncpg.exceptions.UndefinedTableError('relation "place_local_news" does not exist')
        if self.missing_news_story:
            raise asyncpg.exceptions.UndefinedTableError('relation "news_story" does not exist')
        return self.story


def test_detail_serves_news_story_when_place_local_news_is_missing(monkeypatch):
    """#5309: where place_local_news isn't published, /api/news/:id still serves news_story with null archive/author."""
    row = _detail_row(archive_url=None, author=None)
    conn = _NoLocalDetailConn(story=row)
    r = _get_detail(monkeypatch, conn, "s1")
    assert r.status_code == 200
    body = r.json()
    assert body["news_story_id"] == "s1"
    assert body["archive_url"] is None
    assert body["author"] is None
    assert body["citations"] == [
        {"label": body["publisher"] or "Original source", "url": row["url"], "kind": "source"}
    ]
    assert any("place_local_news" not in sql for sql, _ in conn.calls)


def test_detail_fallback_without_place_local_news_still_runs_gates(monkeypatch):
    """#5309: the fallback query without place_local_news still runs the #5298 privacy/name gates."""
    row = _detail_row(title="Arrest of Mary Ann Smith at data center site")
    r = _get_detail(monkeypatch, _NoLocalDetailConn(story=row), "s1")
    assert r.status_code == 404


def test_detail_returns_404_when_both_tables_are_missing(monkeypatch):
    r = _get_detail(monkeypatch, _NoLocalDetailConn(missing_news_story=True), "s1")
    assert r.status_code == 404


def test_excluded_sources_match_the_dbt_seed():
    import csv

    with (_SEEDS / "news_excluded_source.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert {r["host"]: r["publisher_name"] for r in rows} == news_gate.EXCLUDED_SOURCES and len(rows) == len(news_gate.EXCLUDED_SOURCES)
    assert {r["reason_kind"] for r in rows} == {"hate", "advocacy"}
    assert all(r["host"] == r["host"].lower() and not r["host"].startswith("www.") and "/" not in r["host"] and r["note"] for r in rows)
    # Both sides of a question are listed, never one side only (AGENTS.md, "Nonprofit and neutral").
    sides: dict[str, set[str]] = {}
    for r in rows:
        if r["reason_kind"] == "advocacy":
            question, side = r["note"].split(": ")
            sides.setdefault(question, set()).add(side)
    assert sides and all(len(v) == 2 for v in sides.values()), sides


@pytest.mark.parametrize(
    ("url", "publisher"),
    [
        ("https://www.amren.com/news/2026/12/a-story/", None),
        ("http://AMREN.com:443/news", ""),
        ("https://news.vdare.com/posts/1", "Someone"),
        ("https://www.google.com/search?q=headline", "American Renaissance"),
        ("https://www.google.com/search?q=headline", "Daily Stormer"),
        ("https://example.org/a", "www.amren.com"),
        ("https://bearingarms.com/a", "bearingarms.com"),
        ("https://www.everytown.org/press/", "Everytown for Gun Safety"),
    ],
)
def test_a_hate_site_or_one_sides_outlet_is_excluded(url, publisher):
    assert news_gate.is_excluded_source(url, publisher)
    kept, withheld = news_routes.apply_gates([_row(url=url, publisher=publisher)])
    assert kept == [] and withheld == 1


@pytest.mark.parametrize(
    ("url", "publisher"),
    [
        ("https://www.al.com/news/amren.com-story", "AL.com"),
        ("https://notamren.com/a", None),
        ("https://amren.com.example.org/a", None),
        ("https://bradynews.example/a", "Brady Standard-Herald"),
        ("https://www.renaissance-times.example/a", "Renaissance Times"),
        ("https://www.google.com/search?q=amren.com", "The Montgomery Advertiser"),
    ],
)
def test_other_publishers_are_not_excluded(url, publisher):
    assert not news_gate.is_excluded_source(url, publisher)
    assert len(news_routes.apply_gates([_row(url=url, publisher=publisher)])[0]) == 1


def test_detail_page_of_an_excluded_source_is_not_found(monkeypatch):
    """#5603: a story the list leaves out for its publisher can't be read at /news/:id either."""
    r = _get_detail(monkeypatch, _DetailConn(story=_detail_row(url="https://www.amren.com/news/a", publisher="amren.com")))
    assert r.status_code == 404


def test_public_safety_news_leaves_an_excluded_source_out():
    """#5603: a place's public safety news has its own gates; the publisher list holds there too, and isn't counted as a name."""
    from api.routes.place_public_safety import _filter_public_safety_news

    kept, withheld = _filter_public_safety_news(
        [
            _row(news_item_id="a", url="https://www.amren.com/news/a", publisher="amren.com"),
            _row(news_item_id="b", url="https://news.example/b", title="Council approves a second fire station"),
        ]
    )
    assert [i.news_item_id for i in kept] == ["b"] and withheld == 0
