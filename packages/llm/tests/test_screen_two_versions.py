"""#1973: a meeting screened under two question versions keeps both readings."""

from __future__ import annotations

from llm.enrichment import analysis_load_gate
from llm.typesafe import screen_transcripts as st


def _flat(sql: str) -> str:
    return " ".join(sql.split())


def test_primary_key_is_video_and_question_version() -> None:
    sql = _flat(st.CREATE_SQL)
    assert "PRIMARY KEY (video_id, question_version)" in sql
    assert "video_id text PRIMARY KEY" not in sql


def test_upsert_conflicts_on_both_columns_and_keeps_the_version() -> None:
    sql = _flat(st.UPSERT_SQL)
    assert "ON CONFLICT (video_id, question_version) DO UPDATE" in sql
    assert "question_version = EXCLUDED.question_version" not in sql


def test_old_tables_are_widened_in_place() -> None:
    sql = _flat(st.MIGRATE_PK_SQL)
    assert "DROP CONSTRAINT bronze_transcript_screen_jev_pkey" in sql
    assert "PRIMARY KEY (video_id, question_version)" in sql
    # Only when the key is still the single video_id column, so a second run changes nothing.
    assert ") = 1 THEN" in sql


def test_load_gate_reads_one_reading_per_meeting() -> None:
    import inspect

    src = inspect.getsource(analysis_load_gate)
    assert "WHERE s.video_id = y.video_id ORDER BY s.screened_at DESC LIMIT 1" in src
