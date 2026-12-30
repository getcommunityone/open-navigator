"""Topics API (#500): curated "Data centers" topic alongside the CivicSearch taxonomy.

The DB layer is mocked: ``get_db_pool`` returns a fake pool that records SQL and
params and returns canned rows.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import search, topics


class _Conn:
    """A serving copy without the people/position tables (#1293): the /meetings people query fails, so these tests
    cover the plain-list fallback; tests/test_api_topic_said.py covers the people query."""

    def __init__(self, rows=None, total: int = 0, row=None):
        self.rows = rows or []
        self.total = total
        self.row = row
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    @staticmethod
    def _said(sql: str) -> None:
        if "scoped AS (" in sql:
            raise asyncpg.exceptions.UndefinedTableError('relation "meeting_comment" does not exist')

    async def fetch(self, sql: str, *params: Any):
        if "SELECT DISTINCT proposition_slug" in sql:
            return []  # no v4 readings: the v1 path
        self._said(sql)
        self.calls.append((sql, params))
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
        self._said(sql)
        self.calls.append((sql, params))
        return self.total

    async def fetchrow(self, sql: str, *params: Any):
        self._said(sql)
        self.calls.append((sql, params))
        return self.row


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool():
            return _Pool(conn)

        monkeypatch.setattr(topics, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(topics.router)

        async def go():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _get


def test_topic_list_carries_source_and_scoped_meeting_count(get):
    conn = _Conn(rows=[
        dict(topic_id=51, name="Education, schools, students", query_id="education",
             keyword_stats='["school board"]', transcript_occurrences=63046,
             source="civicsearch", meeting_count=14387),
        dict(topic_id=100001, name="Data centers", query_id="data-centers",
             keyword_stats='["data center", "hyperscale"]', transcript_occurrences=0,
             source="curated", meeting_count=81),
    ])
    r = get(conn, "/api/topics", {"state": "ga", "include_inactive": "true"})
    assert r.status_code == 200
    body = r.json()
    assert body[1]["source"] == "curated"
    assert body[1]["meeting_count"] == 81
    assert body[1]["keywords"] == ["data center", "hyperscale"]
    sql, params = conn.calls[0]
    # state is normalized and drives the per-state count + existence filter; no city
    assert params == (None, "GA", None, None)
    assert "browse_entity_state_transcript_count" in sql
    assert "to_jsonb(t) ->> 'source'" in sql


def test_every_topic_gets_the_scoped_count_not_only_curated_ones(get):
    """#504: under a state the CivicSearch topics carry that state's meeting count too."""
    conn = _Conn(rows=[
        dict(topic_id=51, name="Education, schools, students", query_id="education",
             keyword_stats="[]", transcript_occurrences=63046, source="civicsearch", meeting_count=193),
    ])
    body = get(conn, "/api/topics", {"state": "al", "include_inactive": "true"}).json()
    assert body[0]["source"] == "civicsearch" and body[0]["meeting_count"] == 193
    sql, params = conn.calls[0]
    assert params == (None, "AL", None, None)
    count_expr = sql[sql.index("CASE"):sql.index("END AS meeting_count")]
    assert "COALESCE(tmy.meetings, (\n                    SELECT s.transcript_count FROM browse_entity_state_transcript_count s" in count_expr
    assert "COALESCE(tmy.meetings, (\n                    SELECT n.transcript_count FROM browse_transcript_count n" in count_expr
    assert "source" not in count_expr and "curated" not in count_expr  # no per-source branch


def test_topic_count_is_dated_meetings_with_a_state_like_caption_facts(get):
    """#4567: national and state counts read topic_meeting_year (dated, with a state), the same count caption-facts
    and the maps use, in one grouped pass; the browse marts are only the fallback."""
    conn = _Conn(rows=[])
    get(conn, "/api/topics", {"include_inactive": "true"})
    sql, _ = conn.calls[0]
    cte = sql[sql.index("WITH tmy AS"):sql.index("SELECT t.topic_id")]
    assert "FROM topic_meeting_year m" in cte
    assert "m.state_code IS NOT NULL" in cte
    assert "GROUP BY m.topic_id" in cte
    assert "LEFT JOIN tmy ON tmy.topic_id = t.topic_id" in sql
    # Performance guard: no per-topic correlated subquery over the unindexed view (7.6 s live).
    assert "m.topic_id = t.topic_id" not in sql


def test_topic_list_city_grain_uses_place_transcript_counts(get):
    """#590: with state+city, meeting_count comes from browse_entity_place_transcript_count."""
    conn = _Conn(rows=[
        dict(topic_id=46, name="Budget & finance", query_id="budget",
             keyword_stats="[]", transcript_occurrences=100, source="civicsearch", meeting_count=101),
    ])
    body = get(conn, "/api/topics", {"state": "ga", "city": "Atlanta", "include_inactive": "true"}).json()
    assert body[0]["meeting_count"] == 101
    sql, params = conn.calls[0]
    assert params == (None, "GA", "atlanta", "Atlanta")
    assert "browse_entity_place_transcript_count" in sql
    assert "lower(btrim(p.jurisdiction_name))" in sql and "jurisdiction_name ILIKE" not in sql


def test_topic_list_city_count_picks_one_place(get):
    """#1026: '%Tuscaloosa%' also matches 'Tuscaloosa City School District'. The scalar count subquery must return
    one row (else Postgres errors and the list 503s): it prefers the exact city name, then the most meetings."""
    conn = _Conn(rows=[])
    get(conn, "/api/topics", {"state": "AL", "city": "Tuscaloosa"})
    sql, params = conn.calls[0]
    assert params == (None, "AL", "tuscaloosa", "Tuscaloosa")
    count_expr = sql.split("AS meeting_count")[0]
    assert "ORDER BY (lower(p.jurisdiction_name) = lower($4::text)) DESC" in count_expr
    assert "LIMIT 1" in count_expr


def test_topic_list_query_failure_is_503_not_an_empty_list(get):
    class _Broken(_Conn):
        async def fetch(self, sql: str, *params: Any):
            raise RuntimeError("relation does not exist")

    resp = get(_Broken(), "/api/topics")
    assert resp.status_code == 503
    assert resp.json()["detail"] == "Topics are unavailable right now."


def test_topic_list_falls_back_to_browse_counts_without_topic_meeting_year(get):
    """Review of #4581: a database without topic_meeting_year still lists topics, on the browse-mart counts."""

    class _NoTmy(_Conn):
        async def fetch(self, sql: str, *params: Any):
            if "FROM topic_meeting_year" in sql:
                raise asyncpg.exceptions.UndefinedTableError('relation "topic_meeting_year" does not exist')
            return await super().fetch(sql, *params)

    conn = _NoTmy(rows=[dict(topic_id=51, name="Education, schools, students", query_id="education",
                             keyword_stats="[]", transcript_occurrences=10, source="civicsearch", meeting_count=7)])
    r = get(conn, "/api/topics", {"state": "ga", "include_inactive": "true"})
    assert r.status_code == 200
    assert r.json()[0]["meeting_count"] == 7
    sql, params = conn.calls[-1]
    assert "topic_meeting_year" not in sql
    assert "browse_entity_state_transcript_count" in sql
    assert params == (None, "GA", None, None)


def test_topic_list_source_defaults_when_column_missing(get):
    conn = _Conn(rows=[dict(topic_id=1, name="X", query_id=None, keyword_stats=None,
                            transcript_occurrences=3, source=None, meeting_count=None)])
    body = get(conn, "/api/topics").json()
    assert body[0]["source"] == "civicsearch"
    assert body[0]["meeting_count"] is None


def test_topic_meetings_returns_highlighted_passages_in_scope(get):
    conn = _Conn(total=2, rows=[dict(
        video_id="abc123", event_title="County Commission", event_date=date(2026, 9, 2),
        state_code="GA", state="Georgia", city=None, jurisdiction_name="Coweta County",
        video_url="https://www.youtube.com/watch?v=abc123",
        evidence_passage="the proposed <mark>data</mark> <mark>center</mark> on Highway 16",
        n_keyword_hits=2,
    )])
    r = get(conn, "/api/topics/100001/meetings", {"state": "ga", "city": "Coweta", "limit": 6})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["topic_id"] == 100001
    item = body["items"][0]
    assert item["date"] == "2026-09-02"
    assert "<mark>data</mark>" in item["excerpt"]
    count_sql, count_params = conn.calls[0]
    assert "topic_transcript_link" in count_sql
    assert count_params == (100001, "GA", "coweta")
    _, list_params = conn.calls[1]
    assert list_params == (100001, "GA", "coweta", 6, 0)


def test_topic_meetings_national_scope_passes_nulls(get):
    conn = _Conn(total=0, rows=[])
    body = get(conn, "/api/topics/51/meetings").json()
    assert body["total"] == 0 and body["items"] == [] and body["position_counts"] is None and body["default_reason"] is None
    assert conn.calls[0][1] == (51, None, None)


def test_topic_meetings_query_failure_is_503_not_zero_meetings(get):
    class _Broken(_Conn):
        async def fetchval(self, sql: str, *params: Any):
            raise RuntimeError("relation does not exist")

    class _NoFirstPage(_Conn):  # #5615: the page and its counts are one read, so no rows must never stand for a failure
        async def fetch(self, sql: str, *params: Any):
            if "tally AS (" in sql:
                raise RuntimeError("canceling statement due to statement timeout")
            return await super().fetch(sql, *params)

    for conn in (_Broken(), _NoFirstPage()):
        resp = get(conn, "/api/topics/51/meetings")
        assert resp.status_code == 503
        assert resp.json()["detail"] == "Meetings for this topic are unavailable right now."


def test_curated_topic_tsquery_matches_phrases_not_loose_words():
    tq = search._curated_topic_tsquery(
        "Data centers",
        ["data center", "data centre", "data centers", "hyperscale", "server farm"],
    )
    assert tq == (
        "(data <-> center) | (data <-> centre) | (data <-> centers) | hyperscale | (server <-> farm)"
    )


def test_default_curated_topics_match_phrases_and_never_a_bare_flock():
    """The #808 seed rows: hyphens split into adjacent words, brand words stay phrases."""
    assert search._curated_topic_tsquery("Short-term rentals", ["short-term rental", "airbnb"]) == (
        "(short <-> term <-> rental) | airbnb"
    )
    tq = search._curated_topic_tsquery(
        "Flock and license plate readers", ["license plate reader", "flock safety", "flock camera", "alpr"]
    )
    assert tq == "(license <-> plate <-> reader) | (flock <-> safety) | (flock <-> camera) | alpr"
    assert "flock |" not in tq and not tq.endswith("flock")


def test_curated_topic_tsquery_is_injection_safe_and_handles_empty():
    assert search._curated_topic_tsquery("x", ["data' | !center & (farm"]) == (
        "(data <-> center <-> farm)"
    )
    assert search._curated_topic_tsquery("x", ["", "123"]) is None


def test_resolve_topic_tsquery_uses_phrases_for_curated(monkeypatch):
    conn = _Conn(row=dict(name="Data centers", keyword_stats='["data center", "hyperscale"]',
                          source="curated"))

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search.search_postgres, "get_db_pool", pool)
    assert asyncio.run(search.resolve_topic_tsquery(100001)) == "(data <-> center) | hyperscale"


def test_resolve_topic_tsquery_keeps_word_or_for_civicsearch(monkeypatch):
    conn = _Conn(row=dict(name="Police matters", keyword_stats='["police chief"]',
                          source="civicsearch"))

    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search.search_postgres, "get_db_pool", pool)
    assert asyncio.run(search.resolve_topic_tsquery(66)) == "police | matters | chief"
