"""#4638: AI-read meetings match whole words (word_pattern with ~*), not substring ILIKE.

The DB layer is mocked: these tests check the SQL and bound parameters each leg sends,
not live warehouse figures.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

import pytest

from api.routes import search, search_postgres


class _Conn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        return []

    async def fetchval(self, sql, *params):
        self.calls.append((sql, params))
        return 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def execute(self, *a):
        return None

    def acquire(self):
        return self

    transaction = acquire


@pytest.fixture
def conn(monkeypatch):
    c = _Conn()

    async def pool():
        return c

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    # A copy with no stored content_tsv: the one-time lookup for it is not one of the calls under test.
    monkeypatch.setattr(search_postgres, "_stored_transcript_tsv", False)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    return c


def _assert_analyzed_leg_uses_whole_word(sql: str, params: tuple[Any, ...], query: str) -> None:
    expected = search_postgres.word_pattern(query)
    idx = params.index(expected) + 1
    for col in ("em.body_name", "em.jurisdiction_name", "em.meeting_summary", "em.city"):
        assert f"{col} ~* ${idx}" in sql
        assert f"{col} ILIKE" not in sql
    # Child-decision FTS stays intact.
    assert "FROM event_decision d WHERE d.c1_event_id = em.c1_event_id" in sql
    # Transcript title leg still uses its trigram-backed ILIKE parameter.
    like_idx = params.index(search_postgres.like_pattern(query)) + 1
    assert f"t.event_title ILIKE ${like_idx}" in sql


@pytest.mark.parametrize("query", ["oral health", '"oral health"'])
def test_search_events_analyzed_leg_uses_word_pattern(conn, query: str) -> None:
    asyncio.run(search_postgres.search_events_pg(query=query, state="AL"))
    assert len(conn.calls) == 1
    sql, params = conn.calls[0]
    _assert_analyzed_leg_uses_whole_word(sql, params, query)


@pytest.mark.parametrize("query", ["oral health", '"oral health"'])
def test_count_events_analyzed_leg_uses_word_pattern(conn, query: str) -> None:
    asyncio.run(search.count_events(query=query, state="AL"))
    assert len(conn.calls) == 1
    sql, params = conn.calls[0]
    _assert_analyzed_leg_uses_whole_word(sql, params, query)


def test_analyzed_leg_pattern_excludes_behavioral_health() -> None:
    """Confirm the bound pattern sent by search_events_pg/count_events rejects partial-word matches."""
    py_pattern = (
        search_postgres.word_pattern("oral health").replace(r"\m", r"\b").replace(r"\M", r"\b")
    )
    assert re.search(py_pattern, "Oral Health Coalition", re.IGNORECASE)
    assert re.search(py_pattern, "Board of oral  health", re.IGNORECASE)
    assert not re.search(py_pattern, "Behavioral Health Committee", re.IGNORECASE)
    assert not re.search(py_pattern, "Floral Health Clinic", re.IGNORECASE)


def test_browse_without_query_has_no_word_pattern_filter(conn) -> None:
    asyncio.run(search_postgres.search_events_pg(state="AL"))
    asyncio.run(search.count_events(state="AL"))
    assert len(conn.calls) == 2
    for sql, _ in conn.calls:
        assert "em.body_name ~*" not in sql
        assert "em.meeting_summary ~*" not in sql
