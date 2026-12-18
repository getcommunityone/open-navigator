"""#2512: events_text_search's incremental path and its sync post-hook."""
from __future__ import annotations

import itertools
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/events_text_search.sql"
HOOK_SQL = REPO_ROOT / "dbt_project/macros/events_text_search_sync.sql"
CTX = dict(
    ref=lambda name: f"tmp_{name}",
    source=lambda _schema, name: f"tmp_{name}",
    this="tmp_this",
)
_batch = itertools.count()


def _model(incremental: bool, full_run: bool = False) -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(
        is_incremental=lambda: incremental,
        var=lambda name, default=None: full_run if name == "full_run" else default,
        **CTX,
    )


def _hook() -> str:
    raw = HOOK_SQL.read_text(encoding="utf-8")
    body = re.search(r"\{%-?\s*macro events_text_search_sync\(\)\s*-?%\}(.*?)\{%-?\s*endmacro\s*-?%\}", raw, re.S)
    body = re.sub(r"\{#.*?#\}", "", body.group(1), flags=re.S)
    return jinja2.Environment().from_string(body).render(**CTX)


LONG = "the council discussed the budget and voted on the ordinance " * 3
SETUP = f"""
-- Bronze, as the loaders leave it.
CREATE TEMP TABLE tmp_bronze_event_youtube_transcript (
    video_id text, raw_text text, transcript_source text, created_at timestamp, last_updated timestamp
);
INSERT INTO tmp_bronze_event_youtube_transcript VALUES
    ('v_old',   '{LONG}', 'localview', '2026-01-01', NULL),
    ('v_new',   '{LONG}', 'localview', '2026-12-08', NULL),
    ('v_empty', '',       'localview', '2026-01-01', '2026-12-08'),
    ('v_junk',  '{LONG}', 'localview', '2026-01-01', NULL);
CREATE TEMP TABLE tmp_bronze_event_youtube (video_id text, event_id bigint);
INSERT INTO tmp_bronze_event_youtube VALUES ('v_old', 11), ('v_new', 12);
-- The staging view's shape (what events_text_search reads).
CREATE TEMP VIEW tmp_stg_bronze_event_youtube_transcript AS
SELECT row_number() over () AS bronze_transcript_id, y.event_id, b.video_id, b.raw_text, NULL::jsonb AS segments,
       'en'::text AS language, true AS is_auto_generated, b.transcript_source, NULL::text AS transcript_quality,
       100 AS word_count, (coalesce(trim(b.raw_text), '') = '') AS missing_transcript,
       (length(b.raw_text) < 100) AS very_short_transcript, b.created_at, b.last_updated
FROM tmp_bronze_event_youtube_transcript b LEFT JOIN tmp_bronze_event_youtube y ON y.video_id = b.video_id;
CREATE TEMP TABLE tmp_int_event_video_keys (video_id text, event_id bigint);
INSERT INTO tmp_int_event_video_keys VALUES ('v_old', 99);  -- the event mart renumbered v_old's meeting
CREATE TEMP TABLE tmp_int_youtube_gated_video (video_id text);
INSERT INTO tmp_int_youtube_gated_video VALUES ('v_junk');
-- The table as the last run left it.
CREATE TEMP TABLE tmp_this (
    event_id bigint, video_id text, raw_text text, segments jsonb, language text, is_auto_generated boolean,
    transcript_source text, created_at timestamp, source_updated_at timestamp
);
INSERT INTO tmp_this VALUES
    (11,   'v_old',   '{LONG}', NULL, 'en', true, 'localview', '2026-01-01', '2026-01-01'),
    (NULL, 'v_empty', '{LONG}', NULL, 'en', true, 'localview', '2026-01-01', '2026-01-01'),
    (NULL, 'v_junk',  '{LONG}', NULL, 'en', true, 'localview', '2026-01-01', '2026-01-01');
"""


def _merge_and_sync(cur, sql: str) -> None:
    b = f"batch_{next(_batch)}"
    cur.execute(f"CREATE TEMP TABLE {b} AS {sql}")
    cur.execute(f"DELETE FROM tmp_this t USING {b} x WHERE t.video_id = x.video_id")
    cur.execute(f"INSERT INTO tmp_this SELECT * FROM {b}")
    cur.execute(_hook())


@pytest.mark.db
def test_incremental_reads_only_new_rows_and_sync_keeps_it_equal_to_a_rebuild(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_model(incremental=True))
            assert {r[1] for r in cur.fetchall()} == {"v_new"}  # v_empty changed but now fails the filter
            _merge_and_sync(cur, _model(incremental=True))
            cur.execute("SELECT video_id, event_id FROM tmp_this ORDER BY video_id")
            # v_empty (text emptied) and v_junk (gated) are gone; v_old follows the renumbered event.
            assert cur.fetchall() == [("v_new", 12), ("v_old", 99)]
    finally:
        conn.close()


@pytest.mark.db
def test_full_run_reads_every_row(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_model(incremental=True, full_run=True))
            assert {r[1] for r in cur.fetchall()} == {"v_old", "v_new"}
    finally:
        conn.close()


@pytest.mark.db
def test_incremental_heals_a_missing_eligible_row_without_a_timestamp_bump(seeded_db: str) -> None:
    """#1974: a sync delete left the row out; without a bronze timestamp bump, watermark alone never restores it."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            # Simulate a prior sync delete: v_old is still eligible but absent, timestamps unchanged.
            cur.execute("DELETE FROM tmp_this WHERE video_id = 'v_old'")
            cur.execute(_model(incremental=True))
            assert {r[1] for r in cur.fetchall()} == {"v_new", "v_old"}
            _merge_and_sync(cur, _model(incremental=True))
            cur.execute("SELECT video_id, event_id FROM tmp_this ORDER BY video_id")
            # v_junk stays gated-out; v_empty stays filter-failed; v_old is healed.
            assert cur.fetchall() == [("v_new", 12), ("v_old", 99)]
    finally:
        conn.close()
