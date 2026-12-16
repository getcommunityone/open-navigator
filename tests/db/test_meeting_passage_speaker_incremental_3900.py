"""#3900 (PR #3771 review follow-up): fingerprint-based incremental meeting_passage_speaker
and full per-recording stale-row cleanup."""
from __future__ import annotations

import itertools
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
INPUT_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_meeting_passage_speaker_input.sql"
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/meeting_passage_speaker.sql"
SYNC_SQL = REPO_ROOT / "dbt_project/macros/meeting_passage_speaker_sync.sql"
TIER_SQL = REPO_ROOT / "dbt_project/macros/attribution_tier.sql"

_batch = itertools.count()


class _This(str):
    schema = "pg_temp"


def _strip_config(raw: str) -> str:
    raw = re.sub(r"(?m)^--\s*depends_on:.*$", "", raw)
    return re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)


def _macro_body(path: Path, name: str) -> str:
    raw = path.read_text(encoding="utf-8")
    m = re.search(
        r"\{%-?\s*macro\s+" + name + r"\([^)]*\)\s*-?%\}(.*?)\{%-?\s*endmacro\s*-?%\}",
        raw,
        re.DOTALL,
    )
    assert m is not None, f"macro {name} not found in {path}"
    return re.sub(r"\{#.*?#\}", "", m.group(1), flags=re.DOTALL)


def _attribution_tier(expr: str) -> str:
    return (
        f"case when {expr} >= 0.80 then 'high' "
        f"when {expr} >= 0.55 then 'medium' else 'low' end"
    )


def _render_input() -> str:
    body = _strip_config(INPUT_SQL.read_text(encoding="utf-8"))
    return jinja2.Environment().from_string(body).render(
        ref=lambda name: f"tmp_{name}",
        var=lambda name, default=None: "v1" if name == "speaker_attribution_version" else default,
    )


def _render_model(incremental: bool, run_started_at: str, full_run: bool = False) -> str:
    body = _strip_config(MODEL_SQL.read_text(encoding="utf-8"))
    return jinja2.Environment().from_string(body).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: incremental,
        var=lambda name, default=None: (
            full_run
            if name == "full_run"
            else ("v1" if name == "speaker_attribution_version" else default)
        ),
        attribution_tier=_attribution_tier,
        run_started_at=run_started_at,
        this=_This("tmp_mps"),
    )


def _render_scan_table() -> str:
    return jinja2.Environment().from_string(
        _macro_body(SYNC_SQL, "meeting_passage_speaker_scan_table")
    ).render(this=_This("tmp_mps"))


def _render_sync(incremental: bool, run_started_at: str, full_run: bool = False) -> str:
    return jinja2.Environment().from_string(
        _macro_body(SYNC_SQL, "meeting_passage_speaker_sync")
    ).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: incremental,
        var=lambda name, default=None: full_run if name == "full_run" else default,
        run_started_at=run_started_at,
        this=_This("tmp_mps"),
    )


def _refresh_input(cur) -> None:
    cur.execute("DROP TABLE IF EXISTS tmp_int_meeting_passage_speaker_input")
    cur.execute("CREATE TEMP TABLE tmp_int_meeting_passage_speaker_input AS " + _render_input())


def _run_incremental(cur, run_started_at: str, full_run: bool = False) -> None:
    _refresh_input(cur)
    b = f"tmp_batch_{next(_batch)}"
    cur.execute(f"CREATE TEMP TABLE {b} AS " + _render_model(True, run_started_at, full_run=full_run))
    cur.execute(
        f"DELETE FROM tmp_mps t USING {b} x "
        "WHERE t.meeting_passage_speaker_id = x.meeting_passage_speaker_id"
    )
    cur.execute(f"INSERT INTO tmp_mps SELECT * FROM {b}")
    cur.execute(_render_sync(True, run_started_at, full_run=full_run))


SETUP = """
CREATE TEMP TABLE tmp_int_school_board_recording (video_id text);

CREATE TEMP TABLE tmp_speaker_attribution_rules (
    rule_key text,
    attribution_method text,
    attribution_confidence numeric(3, 2)
);
INSERT INTO tmp_speaker_attribution_rules VALUES
    ('passage_after_turn_marker', 'intro_after_turn_marker', 0.40),
    ('passage_chair_call_window', 'chair_call_window',       0.65),
    ('passage_intro_near',        'intro_near_window',       0.85),
    ('passage_intro_window',      'intro_window',            0.60);

CREATE TEMP TABLE tmp_meeting_speaker_intro (
    meeting_speaker_intro_id text,
    video_id text,
    char_offset integer,
    confidence numeric(3, 2),
    pattern_id text,
    speaker_kind text,
    speaker_display_name text,
    speaker_role text
);

CREATE TEMP TABLE tmp_topic_transcript_link (
    topic_transcript_link_id text,
    video_id text,
    evidence_passage text
);

CREATE TEMP TABLE tmp_data_center_meeting_mention (
    data_center_meeting_mention_id text,
    video_id text,
    evidence text
);

CREATE TEMP TABLE tmp_event_documents (
    event_document_id text,
    video_id text,
    document_type text,
    content text,
    content_length integer,
    created_at timestamp
);
"""

# Transcripts long enough for unique >=20-char fragments inside the 2,500-char intro window.
T_SUPPRESS = (
    "Good evening my name is Alice Smith and I oppose the proposed zoning change for our neighborhood block."
)
T_DISQUALIFY = (
    "Good evening my name is Bob Jones and we need to protect the local watershed and creek corridor today. "
    "Also we should review the traffic impact study on Oak Boulevard before approving any rezoning."
)
T_DC = (
    "Hi my name is Carol White and the proposed hyperscale data center substation would sit right beside our park."
)
T_LATE = (
    "Good evening my name is David Green and the new affordable housing trust fund deserves full city council funding."
)


@pytest.mark.db
def test_incremental_fingerprint_handles_all_review_cases_and_matches_full_recompute(seeded_db: str) -> None:
    """Covers all 4 correctness cases from PR #3771 review + EXCEPT parity against full recompute."""
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(_render_scan_table())

            # Initial transcripts & intros for v_suppress, v_disqualify, v_dc (v_dc has no DC mention yet)
            cur.execute(
                """
                INSERT INTO tmp_event_documents VALUES
                    ('d1', 'v_suppress',   'transcript', %s, %s, '2026-12-01 08:00:00'),
                    ('d2', 'v_disqualify', 'transcript', %s, %s, '2026-12-01 08:00:00'),
                    ('d3', 'v_dc',         'transcript', %s, %s, '2026-12-01 08:00:00'),
                    ('d4', 'v_late',       'transcript', %s, %s, '2026-11-01 08:00:00');
                """,
                (
                    T_SUPPRESS, len(T_SUPPRESS),
                    T_DISQUALIFY, len(T_DISQUALIFY),
                    T_DC, len(T_DC),
                    T_LATE, len(T_LATE),
                ),
            )
            cur.execute(
                """
                INSERT INTO tmp_meeting_speaker_intro VALUES
                    ('i_sup',  'v_suppress',   0, 0.90, 'my_name_is', 'resident', 'Alice S.', NULL),
                    ('i_disq', 'v_disqualify', 0, 0.90, 'my_name_is', 'resident', 'Bob J.',   NULL),
                    ('i_dc',   'v_dc',         0, 0.90, 'my_name_is', 'resident', 'Carol W.', NULL);
                """
            )
            cur.execute(
                """
                INSERT INTO tmp_topic_transcript_link VALUES
                    ('ttl_sup',  'v_suppress',   'oppose the <mark>proposed zoning</mark> change for our neighborhood block'),
                    ('ttl_disq', 'v_disqualify', 'protect the local <mark>watershed</mark> and creek corridor … review the <mark>traffic impact</mark> study on Oak Boulevard'),
                    ('ttl_late', 'v_late',       'new <mark>affordable housing</mark> trust fund deserves full city council funding');
                """
            )

            # Run 1: initial full build at T1
            t1 = "2026-12-15 10:00:00+00"
            _refresh_input(cur)
            cur.execute("CREATE TEMP TABLE tmp_mps AS " + _render_model(False, t1))
            cur.execute(_render_sync(False, t1))

            cur.execute("SELECT video_id, speaker_display_name FROM tmp_mps ORDER BY video_id")
            assert cur.fetchall() == [("v_disqualify", "Bob J."), ("v_suppress", "Alice S.")]

            # --- Apply all 4 review mutations before Run 2 (T2) ---
            # 1. Hidden/suppressed name (same intro ID, no timestamp change)
            cur.execute(
                "UPDATE tmp_meeting_speaker_intro SET speaker_display_name = NULL WHERE meeting_speaker_intro_id = 'i_sup'"
            )
            # 2. Disqualify v_disqualify's two-fragment passage by adding a second intro between fragment 1 and 2
            mid_offset = T_DISQUALIFY.index("Also we should")
            cur.execute(
                "INSERT INTO tmp_meeting_speaker_intro VALUES "
                "('i_disq_2', 'v_disqualify', %s, 0.90, 'my_name_is', 'resident', 'Other P.', NULL)",
                (mid_offset,),
            )
            # 3. Add a new data_center_meeting_mention on v_dc (no topic link or transcript change)
            cur.execute(
                "INSERT INTO tmp_data_center_meeting_mention VALUES "
                "('dc_1', 'v_dc', 'proposed hyperscale <mark>data center</mark> substation would sit right beside our park')"
            )
            # 4. Late-arriving intro for v_late whose transcript created_at is 2026-11-01 (older than T1)
            cur.execute(
                "INSERT INTO tmp_meeting_speaker_intro VALUES "
                "('i_late', 'v_late', 0, 0.90, 'my_name_is', 'resident', 'David G.', NULL)"
            )

            # Run 2: incremental build at T2
            t2 = "2026-12-15 12:00:00+00"
            _run_incremental(cur, t2)

            cur.execute(
                "SELECT video_id, passage_source, speaker_display_name FROM tmp_mps ORDER BY video_id"
            )
            got = cur.fetchall()
            assert got == [
                ("v_dc", "data_center", "Carol W."),
                ("v_late", "topic", "David G."),
                ("v_suppress", "topic", None),
            ]

            # 5. EXCEPT both ways against a fresh full recompute (ignoring attributed_at) must be 0 rows
            cur.execute("CREATE TEMP TABLE tmp_full AS " + _render_model(False, t2))
            cols = (
                "meeting_passage_speaker_id, passage_source, topic_transcript_link_id, "
                "data_center_meeting_mention_id, video_id, passage_char_offset, "
                "meeting_speaker_intro_id, intro_char_offset, speaker_kind, "
                "speaker_display_name, speaker_role, attribution_method, "
                "attribution_confidence, attribution_tier, attribution_evidence, attribution_version"
            )
            cur.execute(f"SELECT {cols} FROM tmp_mps EXCEPT SELECT {cols} FROM tmp_full")
            assert cur.fetchall() == []
            cur.execute(f"SELECT {cols} FROM tmp_full EXCEPT SELECT {cols} FROM tmp_mps")
            assert cur.fetchall() == []
    finally:
        conn.close()
