"""#2510: int_transcript_keyword_topic's incremental path and its sync post-hook."""
from __future__ import annotations

import itertools
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_transcript_keyword_topic.sql"
HOOK_SQL = REPO_ROOT / "dbt_project/macros/keyword_topic_sync.sql"
RUN = "2026-12-08 05:00:00+00"
PHRASE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_topic_phrase.sql"


def _phrase_view() -> str:
    """int_topic_phrase (#2683) as a temp view over tmp_civicsearch_topic, so later topic inserts show up in it."""
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", PHRASE_SQL.read_text(encoding="utf-8"), flags=re.S)
    return "CREATE TEMP VIEW tmp_int_topic_phrase AS " + jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}"
    )


class _This(str):
    """dbt's `this`: renders as the table name and has a schema (pg_temp, where the test's temp tables live)."""

    schema = "pg_temp"


CTX = dict(ref=lambda name: f"tmp_{name}", run_started_at=RUN, this=_This("tmp_this"))
_batch = itertools.count()


class _Column(list):
    def values(self) -> list:
        return list(self)


class _Table:
    """The part of dbt's run_query() result the model reads: table.columns[0].values()."""

    def __init__(self, rows: list[tuple]) -> None:
        self.columns = [_Column(r[i] for r in rows) for i in range(len(rows[0]))] if rows else []


def _model(cur, incremental: bool, full_run: bool = False) -> str:
    """Render the model as dbt does at run time; run_query (#3648, the scanned-through mark) runs on `cur`."""

    def run_query(sql: str) -> _Table:
        cur.execute(sql)
        return _Table(cur.fetchall())

    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(
        is_incremental=lambda: incremental,
        var=lambda name, default=None: full_run if name == "full_run" else default,
        execute=True,
        run_query=run_query,
        **CTX,
    )


def _macro(name: str) -> str:
    raw = HOOK_SQL.read_text(encoding="utf-8")
    return re.search(r"\{%-?\s*macro " + name + r"\(\)\s*-?%\}(.*?)\{%-?\s*endmacro\s*-?%\}", raw, re.S).group(1)


def _scan_table() -> str:
    body = re.sub(r"\{#.*?#\}", "", _macro("keyword_topic_scan_table"), flags=re.S)
    return jinja2.Environment().from_string(body).render(**CTX)


def _hook(full_run: bool = False) -> str:
    body = _macro("keyword_topic_sync")
    body = re.sub(r"\{#.*?#\}", "", body, flags=re.S)
    return jinja2.Environment().from_string(body).render(
        var=lambda name, default=None: full_run if name == "full_run" else default, **CTX
    )


SETUP = """
CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, name text, query_id text, source text, keyword_stats jsonb);
INSERT INTO tmp_civicsearch_topic VALUES (100005, 'Guns', 'guns', 'curated', '["firearms", "gun control"]'::jsonb);
CREATE TEMP TABLE tmp_curated_topic_link_rule (query_id text, min_phrase_hits integer);
CREATE TEMP TABLE tmp_int_topic_keyword_hash (topic_id text, topic_keyword_hash text);
INSERT INTO tmp_int_topic_keyword_hash VALUES ('100005', 'h1');
CREATE TEMP TABLE tmp_stg_jev__video_meeting_kind (video_id text, meeting_kind text);
CREATE TEMP TABLE tmp_event_documents (
    video_id text, document_type text, state_code text, jurisdiction_name text, content_length integer,
    content_tsv tsvector, created_at timestamp, event_document_id text DEFAULT md5(random()::text),
    content text DEFAULT ''
);
INSERT INTO tmp_event_documents VALUES
    ('v_old', 'transcript', 'AL', 'Calera',  500, to_tsvector('english', 'ordinance on firearms'), '2026-01-01'),
    ('v_new', 'transcript', 'AL', 'Auburn',  500, to_tsvector('english', 'debate about firearms'), '2026-12-01'),
    ('v_off', 'transcript', 'AL', 'Athens',  500, to_tsvector('english', 'roads and sewers'),       '2026-12-01');
-- The table as an earlier run left it: v_old linked under hash h1, plus a link whose transcript has since left.
CREATE TEMP TABLE tmp_this (
    video_id text, topic_id text, topic_name text, state_code text, jurisdiction_name text, n_phrase_hits integer,
    topic_keyword_hash text, doc_created_at timestamp, _scanned_at timestamptz
);
INSERT INTO tmp_this VALUES
    ('v_old',  '100005', 'Guns', 'AL', 'Calera', 1, 'h1', '2026-01-01', '2026-12-01 00:00:00+00'),
    ('v_gone', '100005', 'Guns', 'AL', 'Gone',   1, 'h1', '2026-01-01', '2026-12-01 00:00:00+00');
"""


def _merge_and_sync(cur, sql: str, full_run: bool = False) -> None:
    """What dbt's delete+insert does with the model's rows, then the post-hook."""
    b = f"batch_{next(_batch)}"
    cur.execute(f"CREATE TEMP TABLE {b} AS {sql}")
    cur.execute(f"DELETE FROM tmp_this t USING {b} x WHERE t.video_id = x.video_id AND t.topic_id = x.topic_id")
    cur.execute(f"INSERT INTO tmp_this SELECT * FROM {b}")
    cur.execute(_hook(full_run))


def _rows(cur) -> set[tuple[str, str]]:
    cur.execute("SELECT video_id, topic_keyword_hash FROM tmp_this")
    return set(cur.fetchall())


@pytest.mark.db
def test_incremental_run_scans_only_new_transcripts_and_drops_departed_ones(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(_model(cur, incremental=True))
            assert {r[0] for r in cur.fetchall()} == {"v_new"}  # v_old was scanned before; v_off has no phrase
            _merge_and_sync(cur, _model(cur, incremental=True))
            assert _rows(cur) == {("v_old", "h1"), ("v_new", "h1")}  # v_gone left event_documents
    finally:
        conn.close()


@pytest.mark.db
def test_changed_keywords_rescan_the_topic_everywhere_and_replace_its_old_links(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute("UPDATE tmp_int_topic_keyword_hash SET topic_keyword_hash = 'h2'")
            cur.execute(_model(cur, incremental=True))
            assert {r[0] for r in cur.fetchall()} == {"v_old", "v_new"}  # whole topic re-scanned
            _merge_and_sync(cur, _model(cur, incremental=True))
            assert _rows(cur) == {("v_old", "h2"), ("v_new", "h2")}
    finally:
        conn.close()


@pytest.mark.db
def test_full_run_flag_rescans_everything_without_a_rebuild(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(_model(cur, incremental=True, full_run=True))
            assert {r[0] for r in cur.fetchall()} == {"v_old", "v_new"}
            _merge_and_sync(cur, _model(cur, incremental=True, full_run=True), full_run=True)
            assert _rows(cur) == {("v_old", "h1"), ("v_new", "h1")}
    finally:
        conn.close()


@pytest.mark.db
def test_topic_with_no_matches_is_recorded_and_not_rescanned_next_run(seeded_db: str) -> None:
    """#2660: a topic that matches nothing leaves no rows; the scan log, not the table, says it was scanned."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(
                "INSERT INTO tmp_civicsearch_topic VALUES (100006, 'Zoning', 'zoning', 'curated', '[\"zoning variance\"]'::jsonb);"
                "INSERT INTO tmp_int_topic_keyword_hash VALUES ('100006', 'hz')"
            )
            _merge_and_sync(cur, _model(cur, incremental=True))
            cur.execute("SELECT topic_id, topic_keyword_hash FROM pg_temp.int_transcript_keyword_topic_scan")
            assert set(cur.fetchall()) == {("100005", "h1"), ("100006", "hz")}
            sql = _model(cur, incremental=True)
            changed = re.search(r"= any \(array\((.*?)\n      \)\)", sql, re.S).group(1)
            cur.execute(changed)
            assert cur.fetchall() == []  # nothing to re-scan: the empty topic is in the scan log
    finally:
        conn.close()
