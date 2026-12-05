"""GET /api/news (#1834): the name gate, the topic-word marking, the route and the empty result."""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

import api.privacy_redaction as pr
from api.routes import news as news_routes


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None):
        self.rows = rows or []
        self.error = error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows

    async def fetchval(self, sql: str, *params: Any):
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
        "news_item_id": "n1", "topic_slug": "data-centers", "title": "Council delays data center vote",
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


def test_empty_result(monkeypatch):
    body = _get(monkeypatch, _Conn([]), {"topic": "data-centers"}).json()
    assert body == {"items": [], "total": 0, "checked_through": None}


def test_missing_relation_is_an_empty_result(monkeypatch):
    body = _get(monkeypatch, _Conn(error=asyncpg.exceptions.UndefinedTableError("news_story"))).json()
    assert body["items"] == [] and body["total"] == 0


def test_limit_above_fifty_is_rejected(monkeypatch):
    assert _get(monkeypatch, _Conn([]), {"limit": 51}).status_code == 422
