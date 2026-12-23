"""Loaders add late columns through core_lib.db.lock_safe, never an unconditional ALTER (#2345)."""
import core_lib.db.lock_safe as ls


def test_council_officials_ddl_has_no_alter_and_uses_helper(monkeypatch):
    from ingestion.municipal import load_council_officials as m

    assert "ADD COLUMN" not in m.CREATE_TABLE_SQL
    calls = []
    monkeypatch.setattr(ls, "ensure_columns", lambda conn, t, c, **k: calls.append((t, dict(c))))

    class Cur:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql): pass

    class Conn:
        def cursor(self): return Cur()
        def commit(self): pass

    m.ensure_target_table(Conn())
    assert calls == [("bronze.bronze_officials_scraped", {"biography": "TEXT"})]


def test_provenance_columns_use_helper(monkeypatch):
    from llm.enrichment import load_analysis_cache_to_bronze as m

    calls = []
    monkeypatch.setattr(ls, "ensure_columns", lambda conn, t, c, **k: calls.append((t, dict(c))))
    m.ensure_provenance_columns(object())
    assert calls == [("bronze.bronze_events_analysis_ai",
                      {"analysis_tier": "VARCHAR(10)", "transcript_source": "TEXT"})]


def test_index_loaders_use_ensure_index_not_inline_create_index():
    from ingestion.news import paste_store
    from ingestion.youtube import official_mentions
    from llm.claude import meeting_digest
    from scrapers.discovery import meeting_source_history

    for ddl in (paste_store.DDL, official_mentions.DDL, meeting_digest.CREATE_SQL,
                meeting_source_history.DDL):
        assert "CREATE INDEX" not in ddl


def test_paste_store_ensure_tables_calls_ensure_index(monkeypatch):
    from ingestion.news import paste_store as m

    calls = []
    monkeypatch.setattr(ls, "ensure_index", lambda conn, t, n, d, **k: calls.append((t, n, d)))

    class Cur:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql): pass

    class Conn:
        def cursor(self): return Cur()
        def commit(self): pass

    m.ensure_tables(Conn())
    assert calls == [("bronze.bronze_news_paste_story", "ix_bronze_news_paste_story_topic_state",
                      "(topic_slug, state_code)")]
