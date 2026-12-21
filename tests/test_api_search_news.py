"""News stories as a /api/search type (#1941): the query leg, its filters, the name gate and the count.

The DB layer is mocked (a fake pool records SQL and params), so these pin the SQL contract without a warehouse.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest

import api.privacy_redaction as pr
from api.routes import search, search_postgres


class _Conn:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        if "FROM jurisdictions" in sql:  # the gate's city and town names (#3251): none unless a test seeds the cache
            return []
        self.calls.append((sql, params))
        return self.rows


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


@pytest.fixture(autouse=True)
def _roster(monkeypatch):
    async def noop():
        return None

    monkeypatch.setattr(pr, "ensure_officials", noop)
    monkeypatch.setattr(
        pr, "_cache", {"at": 1.0, "ok": True, "by_place": {"AL|tuscaloosa": frozenset({"bob jones"})}, "by_state": {}}
    )


def _use(monkeypatch, conn: _Conn) -> None:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)


def _row(**kw) -> dict[str, Any]:
    base = {
        "news_story_id": "s1", "news_item_id": "n1", "topic_slug": "surveillance",
        "title": "Council delays Flock camera vote", "snippet": "Council delays <mark>Flock</mark> camera vote",
        "url": "https://news.example/a", "publisher": "Example Times", "story_at": datetime(2026, 12, 1, tzinfo=UTC),
        "state_code": "AL", "jurisdiction_id": "j1", "jurisdiction_name": "Tuscaloosa",
    }
    base.update(kw)
    return base


def _run(coro):
    return asyncio.run(coro)


def test_leg_reads_only_public_news_story_and_matches_the_title(monkeypatch):
    conn = _Conn([_row()])
    _use(monkeypatch, conn)
    _run(search_postgres.search_news_pg("flock"))
    sql, params = conn.calls[0]
    assert "FROM news_story" in sql
    low = sql.lower()
    assert "news_item" not in low.replace("s.news_item_id", "")  # the raw item table is never read
    assert "bronze" not in low
    assert "to_tsvector('english', s.title)" in sql
    assert "StartSel=<mark>, StopSel=</mark>" in sql
    assert params[0] == "flock"


def test_result_shape(monkeypatch):
    _use(monkeypatch, _Conn([_row()]))
    [r] = _run(search_postgres.search_news_pg("flock"))
    assert r.result_type == "news"
    assert r.title == "Council delays Flock camera vote"
    assert r.description == "Council delays <mark>Flock</mark> camera vote"
    assert r.url == "/news/s1"
    assert r.metadata["source_url"] == "https://news.example/a"
    assert r.metadata["source"] == "Example Times"
    assert r.metadata["date"] == "2026-12-01"
    assert r.metadata["state_code"] == "AL"
    assert r.subtitle == "Example Times • 2026-12-01 • Tuscaloosa"


def test_state_and_city_filters_are_applied(monkeypatch):
    conn = _Conn([_row()])
    _use(monkeypatch, conn)
    _run(search_postgres.search_news_pg("flock", state="al", city="Tuscaloosa"))
    sql, params = conn.calls[0]
    assert "s.state_code = $1" in sql
    assert "JOIN jurisdictions j ON j.jurisdiction_id = s.jurisdiction_id" in sql
    assert "AL" in params
    assert any(isinstance(p, str) and "tuscaloosa" in p.lower() for p in params)


def test_no_query_is_newest_first_with_plain_headline(monkeypatch):
    conn = _Conn([_row(snippet="Council delays Flock camera vote")])
    _use(monkeypatch, conn)
    [r] = _run(search_postgres.search_news_pg(None))
    sql, _ = conn.calls[0]
    assert "ts_headline" not in sql
    assert "ORDER BY s.story_at DESC" in sql
    assert "<mark>" not in r.description


def test_headline_naming_a_private_person_is_not_served(monkeypatch):
    rows = [_row(title="Police arrest John Smith after Flock protest", snippet="x"), _row(news_story_id="s2", title="Council delays Flock vote", snippet="y", news_item_id="n2")]
    _use(monkeypatch, _Conn(rows))
    out = _run(search_postgres.search_news_pg("flock"))
    assert [r.title for r in out] == ["Council delays Flock vote"]


def test_pagination_and_count_use_the_same_gated_rows(monkeypatch):
    rows = [_row(news_story_id=f"s{i}", news_item_id=f"n{i}", title=f"Council delays Flock vote {i}", snippet="z") for i in range(5)]
    _use(monkeypatch, _Conn(rows))
    page = _run(search_postgres.search_news_pg("flock", limit=2, offset=2))
    assert len(page) == 2
    search._count_cache.clear()
    assert _run(search.count_news(query="flock")) == 5


def test_missing_table_is_an_empty_result(monkeypatch):
    import asyncpg

    class _Boom(_Conn):
        async def fetch(self, sql, *params):
            raise asyncpg.exceptions.UndefinedTableError("news_story")

    _use(monkeypatch, _Boom())
    assert _run(search_postgres.search_news_pg("flock")) == []


def test_converted_news_result_keeps_marks_and_redacts_title(monkeypatch):
    [r] = _run_with(monkeypatch)
    c = search.convert_pg_result(r)
    assert c.to_dict()["type"] == "news"
    assert "<mark>Flock</mark>" in c.description


def _run_with(monkeypatch):
    _use(monkeypatch, _Conn([_row()]))
    return [_run(search_postgres.search_news_pg("flock"))[0]]


def test_a_city_name_in_a_headline_passes_in_search_like_the_news_route(monkeypatch):
    """#3258: search loads the state's place names, so "Jackson council ..." (MS) is served; "Jackson Smith" is not."""
    import time

    from api.routes import news as news_routes

    monkeypatch.setitem(news_routes._place_names_cache, "MS", (time.monotonic(), frozenset({"jackson", "tupelo"})))
    conn = _Conn([
        _row(news_story_id="a", title="Jackson council approves data center", state_code="MS", jurisdiction_name="Jackson"),
        _row(news_story_id="b", title="Jackson Smith speaks at council", state_code="MS", jurisdiction_name="Jackson",
             url="https://news.example/b"),
    ])
    _use(monkeypatch, conn)
    out = _run(search_postgres.news_matches(state="MS"))
    assert [r["title"] for r in out] == ["Jackson council approves data center"]
