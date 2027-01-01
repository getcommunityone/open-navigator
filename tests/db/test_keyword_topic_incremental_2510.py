"""#2510, #2620: int_transcript_keyword_topic's incremental path, its sync post-hook and the video scan log."""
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
SCAN_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_transcript_keyword_scan.sql"
PHRASE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_topic_phrase.sql"
BATCH_SQL = REPO_ROOT / "dbt_project/macros/keyword_scan_batch.sql"


def _vars(full_run: bool = False, batch: int | None = None):
    """dbt's var(): full_run and keyword_scan_batch (#4582) as the test sets them."""
    return lambda name, default=None: {"full_run": full_run, "keyword_scan_batch": batch}.get(name, default)


def _batch_macro(batch: int | None):
    """The keyword_scan_batch macro (#4582), rendered as dbt would call it from either model."""
    raw = BATCH_SQL.read_text(encoding="utf-8")
    body = re.search(r"\{% macro keyword_scan_batch\(scan_log, video_column\) %\}(.*?)\{% endmacro %\}", raw, re.S).group(1)
    body = re.sub(r"\{#.*?#\}", "", body, flags=re.S)
    template = jinja2.Environment().from_string(body)
    return lambda scan_log, video_column: template.render(
        scan_log=scan_log, video_column=video_column, var=_vars(batch=batch), ref=lambda name: f"tmp_{name}"
    )


def _phrase_view() -> str:
    """int_topic_phrase (#2683) as a temp view over tmp_civicsearch_topic, so later topic inserts show up in it."""
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", PHRASE_SQL.read_text(encoding="utf-8"), flags=re.S)
    return "CREATE TEMP VIEW tmp_int_topic_phrase AS " + jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}"
    )


class _This(str):
    """dbt's `this`: renders as the table name and has a schema (pg_temp, where the test's temp tables live)."""

    schema = "pg_temp"


class _ScanThis(str):
    """`this` for int_transcript_keyword_scan: the scan log the topic model reads by schema and name."""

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


def _model(cur, incremental: bool, full_run: bool = False, batch: int | None = None) -> str:
    """Render the model as dbt does at run time; run_query (#3648, the scanned-through mark) runs on `cur`."""

    def run_query(sql: str) -> _Table:
        cur.execute(sql)
        return _Table(cur.fetchall())

    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(
        is_incremental=lambda: incremental,
        var=_vars(full_run, batch),
        execute=True,
        run_query=run_query,
        keyword_scan_batch=_batch_macro(batch),
        **CTX,
    )


def _scan_model(incremental: bool = True, full_run: bool = False, batch: int | None = None) -> str:
    """int_transcript_keyword_scan (#2620) as dbt renders it, writing into pg_temp.int_transcript_keyword_scan."""
    raw = SCAN_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A--[^\n]*\n\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(
        is_incremental=lambda: incremental,
        var=_vars(full_run, batch),
        ref=CTX["ref"],
        run_started_at=RUN,
        this=_ScanThis("pg_temp.int_transcript_keyword_scan"),
        keyword_scan_batch=_batch_macro(batch),
    )


def _macro(name: str) -> str:
    raw = HOOK_SQL.read_text(encoding="utf-8")
    return re.search(r"\{%-?\s*macro " + name + r"\(\)\s*-?%\}(.*?)\{%-?\s*endmacro\s*-?%\}", raw, re.S).group(1)


def _scan_table() -> str:
    body = re.sub(r"\{#.*?#\}", "", _macro("keyword_topic_scan_table"), flags=re.S)
    return jinja2.Environment().from_string(body).render(**CTX)


def _scan_log_table() -> str:
    body = re.sub(r"\{#.*?#\}", "", _macro("keyword_scan_table"), flags=re.S)
    return jinja2.Environment().from_string(body).render(**CTX)


def _setup(cur) -> None:
    """The fixtures, plus a scan log that holds v_old (scanned by an earlier run) and nothing else."""
    cur.execute(SETUP)
    cur.execute(_scan_log_table())
    cur.execute(
        "INSERT INTO pg_temp.int_transcript_keyword_scan VALUES ('v_old', 'vocab1', '2026-01-01', '2026-12-01 00:00:00+00', 500)"
    )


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
    content text DEFAULT '', document_source text DEFAULT 'localview'
);
INSERT INTO tmp_event_documents VALUES
    ('v_old', 'transcript', 'AL', 'Calera',  500, to_tsvector('english', 'ordinance on firearms'), '2026-01-01'),
    ('v_new', 'transcript', 'AL', 'Auburn',  500, to_tsvector('english', 'debate about firearms'), '2026-12-01'),
    ('v_off', 'transcript', 'AL', 'Athens',  500, to_tsvector('english', 'roads and sewers'),       '2026-12-01');
CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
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
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(_model(cur, incremental=True))
            assert {r[0] for r in cur.fetchall()} == {"v_new"}  # v_old was scanned before; v_off has no phrase
            _merge_and_sync(cur, _model(cur, incremental=True))
            assert _rows(cur) == {("v_old", "h1"), ("v_new", "h1")}  # v_gone left event_documents
    finally:
        conn.close()


@pytest.mark.db
def test_reviewed_state_reaches_new_links_and_saved_ones(seeded_db: str) -> None:
    """#5237: Hammond, Indiana meetings kept counting for Illinois, because a link took its transcript's state."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(
                "INSERT INTO tmp_int_transcript_place_correction VALUES ('v_old', 'GA', 'Georgia'), ('v_new', 'IN', 'Indiana')"
            )
            _merge_and_sync(cur, _model(cur, incremental=True))
            cur.execute("SELECT video_id, state_code, jurisdiction_name FROM tmp_this")
            assert set(cur.fetchall()) == {("v_old", "GA", "Calera"), ("v_new", "IN", "Auburn")}
            # Corrections that no longer name these recordings: the transcript's own state comes back.
            cur.execute("UPDATE tmp_int_transcript_place_correction SET video_id = 'another_' || video_id")
            cur.execute(_hook())
            cur.execute("SELECT DISTINCT state_code FROM tmp_this")
            assert cur.fetchall() == [("AL",)]
    finally:
        conn.close()


@pytest.mark.db
def test_changed_keywords_rescan_the_topic_everywhere_and_replace_its_old_links(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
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
            _setup(cur)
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
            _setup(cur)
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


@pytest.mark.db
def test_backfilled_transcript_with_an_old_created_at_is_scanned(seeded_db: str) -> None:
    """#2620: a transcript older than the newest scanned one was skipped by the created_at high-water mark."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute(
                "INSERT INTO tmp_event_documents VALUES "
                "('v_backfill', 'transcript', 'AL', 'Athens', 500, to_tsvector('english', 'a firearms ordinance'), '2025-06-01')"
            )
            cur.execute(_model(cur, incremental=True))
            assert {r[0] for r in cur.fetchall()} == {"v_new", "v_backfill"}
    finally:
        conn.close()


@pytest.mark.db
def test_refetched_transcript_is_scanned_again(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute("UPDATE tmp_event_documents SET created_at = '2026-12-05' WHERE video_id = 'v_old'")
            cur.execute(_model(cur, incremental=True))
            assert "v_old" in {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


@pytest.mark.db
def test_video_with_no_topic_match_is_logged_and_not_scanned_again(seeded_db: str) -> None:
    """#2620: the topic table holds no row for a video that matched nothing, so the scan log must."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            _merge_and_sync(cur, _model(cur, incremental=True))
            assert _rows(cur) == {("v_old", "h1"), ("v_new", "h1")}  # v_off matched no topic: no row here

            cur.execute(
                "UPDATE tmp_int_topic_keyword_hash SET topic_keyword_hash = topic_keyword_hash"
            )
            cur.execute(f"INSERT INTO pg_temp.int_transcript_keyword_scan {_scan_model()}")
            cur.execute("SELECT video_id, topic_keyword_hash FROM pg_temp.int_transcript_keyword_scan")
            logged = set(cur.fetchall())
            assert {v for v, _ in logged} == {"v_old", "v_new", "v_off"}
            assert len({h for v, h in logged if v in ("v_new", "v_off")}) == 1

            cur.execute(_scan_model())
            assert cur.fetchall() == []  # nothing left to log
            cur.execute(_model(cur, incremental=True))
            assert cur.fetchall() == []  # nothing left to scan: v_off is not re-scanned
    finally:
        conn.close()


@pytest.mark.db
def test_transcript_cleaned_in_place_is_scanned_again_once(seeded_db: str) -> None:
    """#5193: a clean-up changes the text and keeps created_at; the logged length sends the video back once."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            cur.execute("UPDATE tmp_event_documents SET content_length = 480 WHERE video_id = 'v_old'")
            cur.execute(_model(cur, incremental=True))
            assert "v_old" in {r[0] for r in cur.fetchall()}
            # A batch of the whole backlog holds it too, and both models agree.
            cur.execute(_model(cur, incremental=True, batch=3))
            assert "v_old" in {r[0] for r in cur.fetchall()}
            cur.execute(_scan_model(batch=3))
            assert {r[0] for r in cur.fetchall()} == {"v_old", "v_new", "v_off"}
            cur.execute(f"INSERT INTO pg_temp.int_transcript_keyword_scan {_scan_model()}")
            cur.execute(_model(cur, incremental=True))
            assert cur.fetchall() == []
            cur.execute(_scan_model())
            assert cur.fetchall() == []
    finally:
        conn.close()


@pytest.mark.db
def test_older_scan_log_gets_the_length_except_where_stamps_were_scanned(seeded_db: str) -> None:
    """#5193: LocalView transcripts logged before the clean-up finished keep no length; the rest are filled in."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(
                "CREATE TEMP TABLE int_transcript_keyword_scan (video_id text NOT NULL, topic_keyword_hash text NOT NULL, "
                "doc_created_at timestamp NOT NULL, scanned_at timestamptz NOT NULL, "
                "PRIMARY KEY (video_id, topic_keyword_hash))"
            )
            cur.execute("UPDATE tmp_event_documents SET document_source = 'openpublica' WHERE video_id = 'v_off'")
            cur.execute(
                "INSERT INTO pg_temp.int_transcript_keyword_scan VALUES "
                "('v_old', 'vocab1', '2026-01-01', '2026-12-23 18:00:00+00'), "
                "('v_new', 'vocab1', '2026-12-01', '2026-12-24 12:00:00+00'), "
                "('v_off', 'vocab1', '2026-12-01', '2026-12-23 18:00:00+00')"
            )
            for _ in range(2):  # the second run changes nothing
                cur.execute(_scan_log_table())
                cur.execute("SELECT video_id, content_length FROM pg_temp.int_transcript_keyword_scan")
                assert dict(cur.fetchall()) == {"v_old": None, "v_new": 500, "v_off": 500}
            cur.execute(_scan_model())
            assert {r[0] for r in cur.fetchall()} == {"v_old"}
    finally:
        conn.close()


@pytest.mark.db
def test_a_batch_scans_and_logs_the_same_newest_videos_first(seeded_db: str) -> None:
    """#4582: keyword_scan_batch limits a run to the newest unscanned videos; both models pick the same ones."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_phrase_view())
            cur.execute(_scan_table())
            # v_new and v_off are both unscanned and dated 2026-12-01; the tie goes to the lower video_id.
            cur.execute(_model(cur, incremental=True, batch=1))
            assert {r[0] for r in cur.fetchall()} == {"v_new"}
            cur.execute(_scan_model(batch=1))
            assert {r[0] for r in cur.fetchall()} == {"v_new"}
            cur.execute(f"INSERT INTO pg_temp.int_transcript_keyword_scan {_scan_model(batch=1)}")
            # The next batch takes the one left, which matches no topic and is logged all the same.
            cur.execute(_model(cur, incremental=True, batch=1))
            assert cur.fetchall() == []
            cur.execute(_scan_model(batch=1))
            assert {r[0] for r in cur.fetchall()} == {"v_off"}
    finally:
        conn.close()


@pytest.mark.db
def test_scan_log_full_run_relogs_every_video(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute(_scan_model(incremental=True, full_run=True))
            assert {r[0] for r in cur.fetchall()} == {"v_old", "v_new", "v_off"}
    finally:
        conn.close()


@pytest.mark.db
def test_scan_log_sync_adds_the_primary_key_and_drops_departed_videos(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            _setup(cur)
            cur.execute("DROP TABLE tmp_this")
            cur.execute("CREATE TEMP TABLE tmp_this AS SELECT * FROM pg_temp.int_transcript_keyword_scan WITH NO DATA")
            cur.execute(
                "INSERT INTO tmp_this VALUES ('v_old', 'vocab1', '2026-01-01', now()), ('v_gone', 'vocab1', '2026-01-01', now())"
            )
            body = re.sub(r"\{#.*?#\}", "", _macro("keyword_scan_sync"), flags=re.S)
            hook = jinja2.Environment().from_string(body).render(**CTX)
            cur.execute(hook)
            cur.execute("SELECT count(*) FROM pg_constraint WHERE conrelid = 'tmp_this'::regclass AND contype = 'p'")
            assert cur.fetchone()[0] == 1
            cur.execute(hook)  # idempotent
            cur.execute("SELECT video_id FROM tmp_this")
            assert [r[0] for r in cur.fetchall()] == ["v_old"]
    finally:
        conn.close()


@pytest.mark.db
def test_source_year_with_transcripts_and_no_topic_rows_is_flagged(seeded_db: str) -> None:
    """#2620: the dbt test assert_keyword_topic_covers_every_source_year, run on fixtures.

    #6004: in a batched run, 'archive' 2012 has 25 transcripts and 3 scanned, so it is waiting, not missed.
    """
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_event_documents (
                    video_id text, document_type text, document_source text, state_code text, event_date date,
                    content_length integer, content_tsv tsvector, created_at timestamptz DEFAULT '2026-01-01');
                CREATE TEMP TABLE tmp_stg_jev__video_meeting_kind (video_id text, meeting_kind text);
                CREATE TEMP TABLE tmp_int_transcript_keyword_topic (video_id text);
                CREATE TEMP TABLE tmp_int_transcript_keyword_scan (video_id text, doc_created_at timestamptz, content_length integer);
                INSERT INTO tmp_event_documents
                    SELECT 'a' || g, 'transcript', 'youtube', 'AL', '2024-05-01', 100, to_tsvector('x') FROM generate_series(1, 25) g;
                INSERT INTO tmp_event_documents
                    SELECT 'b' || g, 'transcript', 'localview', 'AL', '2019-05-01', 100, to_tsvector('x') FROM generate_series(1, 25) g;
                INSERT INTO tmp_event_documents
                    SELECT 'c' || g, 'transcript', 'archive', 'AL', '2012-05-01', 100, to_tsvector('x') FROM generate_series(1, 25) g;
                INSERT INTO tmp_int_transcript_keyword_scan
                    SELECT video_id, created_at, content_length FROM tmp_event_documents
                    WHERE document_source <> 'archive' OR video_id IN ('c1', 'c2', 'c3');
                INSERT INTO tmp_int_transcript_keyword_topic SELECT 'a' || g FROM generate_series(1, 3) g;
                """
            )
            raw = (REPO_ROOT / "dbt_project/tests/assert_keyword_topic_covers_every_source_year.sql").read_text()
            raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", raw, flags=re.S)
            template = jinja2.Environment().from_string(raw)

            def flagged(batch: int | None) -> list[tuple[str, int]]:
                cur.execute(template.render(ref=lambda name: f"tmp_{name}", var=lambda _name, default=None: batch or default))
                return sorted((r[0], r[1]) for r in cur.fetchall())

            assert flagged(None) == [("archive", 2012), ("localview", 2019)]
            assert flagged(10000) == [("localview", 2019)]
    finally:
        conn.close()
