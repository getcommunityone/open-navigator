"""Tests for search overhaul (#4900): phrase boost, whole-word leaders, per_type, and Datamuse related terms."""
import asyncio
from unittest.mock import MagicMock

from api.routes import search, search_postgres


def test_phrase_boost_sql_single_word_is_zero():
    assert search_postgres.phrase_boost_sql("tsv", "dental", 1) == "0"
    assert search_postgres.phrase_boost_sql("tsv", "", 1) == "0"
    assert search_postgres.phrase_boost_sql("tsv", None, 1) == "0"
    # Never emit bare "0 DESC" in PostgreSQL ORDER BY (position 0 error).
    assert search_postgres.phrase_boost_order_sql("tsv", "dental", 1) == ""
    assert search_postgres.phrase_boost_order_sql("tsv", "oral health", 2).endswith("DESC, ")


def test_phrase_boost_sql_multi_word_uses_phraseto_tsquery():
    sql = search_postgres.phrase_boost_sql("d.search_tsv", "oral health", 2)
    assert "phraseto_tsquery('english', $2)" in sql
    assert "d.search_tsv @@" in sql
    assert "THEN 1 ELSE 0 END" in sql

    quoted = search_postgres.phrase_boost_sql("to_tsvector('english', name)", '"oral health"', 1)
    assert "phraseto_tsquery('english', $1)" in quoted


def test_clean_datamuse_terms_filters_noise_and_duplicates():
    raw = [
        {"word": "oral health"},  # matches query -> dropped
        {"word": "dental care"},
        {"word": "Dental Care"},  # duplicate -> dropped
        {"word": "affordable housing in canada"},  # contains " in " -> dropped
        {"word": "very long phrase with too many words"},  # > 4 words -> dropped
        {"word": "dentistry"},
    ]
    cleaned = search._clean_datamuse_terms(raw, "oral health", 5)
    assert cleaned == ["dental care", "dentistry"]


def test_search_related_terms_fails_open(monkeypatch):
    search._DATAMUSE_CACHE.clear()

    def _boom(*_args, **_kwargs):
        raise TimeoutError("timed out")

    monkeypatch.setattr(search, "_fetch_datamuse_sync", _boom)
    result = asyncio.run(search.search_related_terms(q="oral health", max=5))
    assert result == {
        "query": "oral health",
        "suggestions": [],
        "related": [],
        "source": "unavailable",
    }


def test_search_related_terms_caches_success(monkeypatch):
    search._DATAMUSE_CACHE.clear()
    calls = []

    def _ok(q, max_items):
        calls.append((q, max_items))
        return {
            "query": q,
            "suggestions": ["oral health"],
            "related": ["dental care", "dentistry"],
            "source": "datamuse",
        }

    monkeypatch.setattr(search, "_fetch_datamuse_sync", _ok)
    first = asyncio.run(search.search_related_terms(q="oral health", max=5))
    second = asyncio.run(search.search_related_terms(q="oral health", max=5))
    assert first["source"] == "datamuse"
    assert first["related"] == ["dental care", "dentistry"]
    assert second == first
    assert len(calls) == 1


def test_search_officials_pg_uses_whole_word_pattern(monkeypatch):
    captured = []

    class _Conn:
        async def fetch(self, sql, *params):
            captured.append((sql, params))
            return []

    class _Acquire:
        def __init__(self, conn):
            self.conn = conn

        async def __aenter__(self):
            return self.conn

        async def __aexit__(self, *args):
            return False

    class _Pool:
        def __init__(self, conn):
            self.conn = conn

        def acquire(self):
            return _Acquire(self.conn)

    async def _fake_pool():
        return _Pool(_Conn())

    monkeypatch.setattr(search_postgres, "get_db_pool", _fake_pool)
    asyncio.run(search_postgres.search_officials_pg("oral health", limit=5))
    assert len(captured) == 1
    sql, params = captured[0]
    assert "~*" in sql
    assert any(r"\moral\s+health\M" in str(p) for p in params)


def test_newsletter_count_skips_jurisdictions_join_without_place_scope():
    sql_nat, _ = search_postgres.newsletter_matches_sql("budget", count_only=True)
    assert "JOIN jurisdictions" not in sql_nat
    sql_browse, _ = search_postgres.newsletter_matches_sql(None, count_only=True)
    assert "JOIN jurisdictions" not in sql_browse
    sql_state, _ = search_postgres.newsletter_matches_sql("budget", state="GA", count_only=True)
    assert "JOIN jurisdictions" in sql_state


def test_fetch_datamuse_sync_runs_both_endpoints(monkeypatch):
    calls = []

    class _Resp:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def _fake_get(url, params=None, headers=None, timeout=None):
        calls.append(url)
        if url.endswith("/sug"):
            return _Resp([{"word": "oral health"}, {"word": "rural health"}])
        return _Resp([{"word": "dental care"}, {"word": "dentistry"}])

    monkeypatch.setattr(search.requests, "get", _fake_get)
    out = search._fetch_datamuse_sync("oral health", 5)
    assert out["source"] == "datamuse"
    assert out["suggestions"] == ["rural health"]
    assert out["related"] == ["dental care", "dentistry"]
    assert len(calls) == 2
