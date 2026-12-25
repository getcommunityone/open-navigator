"""A name in double quotes matches those words together, in order, in meetings and transcripts (#4366).

The DB layer is mocked: these tests check the SQL each leg sends, not warehouse figures.
"""

from __future__ import annotations

import asyncio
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

    async def nothing(*a, **k):
        return None

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    monkeypatch.setattr("api.privacy_redaction.ensure_officials", nothing)
    monkeypatch.setattr("api.routes.news.ensure_place_names", nothing)
    monkeypatch.setattr(search, "_count_cache", {})
    monkeypatch.setattr(search, "_count_cache_ttl", {})
    return c


LEGS = {
    "meetings": (search_postgres.search_events_pg, search.count_events),
    "documents": (search_postgres.search_documents_pg, search.count_documents),
    "meeting_documents": (search_postgres.search_meeting_documents_pg, search.count_meeting_documents),
}


def _sql(conn: _Conn) -> str:
    return "\n".join(s for s, _ in conn.calls)


@pytest.mark.parametrize("kind", sorted(LEGS))
@pytest.mark.parametrize("which", [0, 1], ids=["rows", "count"])
def test_a_quoted_name_is_a_phrase_in_rows_and_counts(conn, kind, which) -> None:
    asyncio.run(LEGS[kind][which](query='"delta dental"', state="AL"))
    sql = _sql(conn)
    assert "websearch_to_tsquery('english'" in sql
    assert "plainto_tsquery('english'" not in sql  # every text match on the reader's words is the phrase
    likes = [p for _, ps in conn.calls for p in ps if isinstance(p, str) and p.startswith("%")]
    assert all('"' not in p for p in likes)  # a title never holds the quote marks


@pytest.mark.parametrize("kind", sorted(LEGS))
@pytest.mark.parametrize("which", [0, 1], ids=["rows", "count"])
def test_words_without_quotes_search_as_before(conn, kind, which) -> None:
    asyncio.run(LEGS[kind][which](query="delta dental", state="AL"))
    sql = _sql(conn)
    assert "plainto_tsquery('english'" in sql
    assert "websearch_to_tsquery" not in sql


def test_the_phrase_rule() -> None:
    assert search_postgres.is_phrase_query('"CareJourney"')
    assert search_postgres.is_phrase_query('"american dental association" fluoride')
    assert not search_postgres.is_phrase_query("care journey")
    assert not search_postgres.is_phrase_query(None)
    assert search_postgres.text_tsquery('"delta dental"', 3) == "websearch_to_tsquery('english', $3)"
    assert search_postgres.text_tsquery("delta dental", 3) == "plainto_tsquery('english', $3)"
    assert search_postgres.like_pattern('"Delta Dental"') == "%Delta Dental%"


def test_transcript_rows_use_the_phrase_only_when_asked() -> None:
    assert "websearch_to_tsquery('english', $2)" in search_postgres.transcript_rows_sql(1, 2, True)
    assert "plainto_tsquery('english', $2)" in search_postgres.transcript_rows_sql(1, 2)
    assert search_postgres.transcript_rows_sql(None, None, True) == "event_documents ed"


def test_quoted_and_plain_counts_are_cached_apart(conn) -> None:
    asyncio.run(search.count_documents(query='"delta dental"'))
    asyncio.run(search.count_documents(query="delta dental"))
    assert len(search._count_cache) == 2


def test_decision_quote_marks_the_words_the_search_matched(monkeypatch) -> None:
    """The snippet reads quotes and "or" the way the filter does (#5267), so it quotes the matching passage."""
    conn = _Conn()

    async def pool():
        return conn

    monkeypatch.setattr(search_postgres, "get_db_pool", pool)
    asyncio.run(search_postgres.search_decisions_pg('"tax incentive" or "tax abatement"', None, limit=3))
    sql = next(s for s, _ in conn.calls if "ts_headline" in s)
    assert "plainto_tsquery" not in sql
    assert sql.count("websearch_to_tsquery") >= 2
