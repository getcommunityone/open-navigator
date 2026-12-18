"""#2007: stg_question_instance deduplicates on instance_id across bronze and curated seed, curated winning."""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/staging/policy_questions/stg_question_instance.sql"


def _render_model() -> str:
    env = jinja2.Environment()
    raw = MODEL_SQL.read_text(encoding="utf-8")
    return env.from_string(raw).render(
        source=lambda _src, name: f"tmp_{name}",
        ref=lambda name: f"tmp_{name}",
        heal_jurisdiction_name=lambda col, _a, fallback: f"coalesce({fallback}, {col})",
        jurisdiction_county_code_regex=lambda: "'^c-[A-Z]{2}-[0-9]+$'",
    )


@pytest.mark.db
def test_stg_question_instance_deduplicates_with_curated_winning(seeded_db: str) -> None:
    sql = _render_model()
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_bronze_question_instance (
                    instance_id text,
                    question_id text,
                    source_type text,
                    source_id text,
                    state_code text,
                    jurisdiction_name text,
                    city text,
                    outcome_raw text,
                    occurred_at timestamptz,
                    session text,
                    assign_score double precision
                );
                CREATE TEMP TABLE tmp_curated_question_instance (
                    question_id text,
                    source_id text,
                    state_code text,
                    jurisdiction_name text,
                    city text,
                    outcome_raw text,
                    occurred_at text
                );
                CREATE TEMP TABLE tmp_int_jurisdictions (
                    jurisdiction_id text,
                    geoid text,
                    name text,
                    jurisdiction_type text
                );
                CREATE TEMP TABLE tmp_event_decision (
                    event_decision_id text,
                    analysis_id integer,
                    headline text,
                    decision_statement text,
                    extracted_at timestamptz
                );
                CREATE TEMP TABLE tmp_event_meeting (
                    event_meeting_id integer,
                    meeting_date text,
                    event_date text
                );

                -- Same (local_decision, dec-1, q-dc) in BOTH bronze and curated with different outcomes/scores:
                -- curated must win on collision; non-colliding bronze row dec-2 must remain.
                INSERT INTO tmp_bronze_question_instance VALUES
                    (md5('local_decision|dec-1|q-dc'), 'q-dc', 'local_decision', 'dec-1', 'GA', 'Camden County', NULL, 'Discussed', '2026-05-29 04:00:00+00', NULL, 0.82),
                    (md5('local_decision|dec-2|q-dc'), 'q-dc', 'local_decision', 'dec-2', 'AL', 'Auburn', 'Auburn', 'Approved', '2026-06-05 05:00:00+00', NULL, 0.77);

                INSERT INTO tmp_curated_question_instance VALUES
                    ('q-dc', 'dec-1', 'GA', 'Camden County', '', 'Moratorium adopted', '2026-05-29 04:48:35');

                -- Meeting dates so #4191 join succeeds; curated seed date still wins via priority.
                INSERT INTO tmp_event_meeting VALUES
                    (1, '2026-05-20', NULL),
                    (2, '2026-06-01', NULL);
                INSERT INTO tmp_event_decision VALUES
                    ('dec-1', 1, 'Moratorium', 'A moratorium was adopted.', '2026-05-29 04:00:00+00'),
                    ('dec-2', 2, 'Approved', 'Approved the request.', '2026-06-05 05:00:00+00');
                """
            )
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            rows = {r[cols.index("source_id")]: r for r in cur.fetchall()}

        assert len(rows) == 2
        # Curated row won for dec-1: assign_score=1.0 and outcome_normalized='moratorium'.
        assert rows["dec-1"][cols.index("outcome_raw")] == "Moratorium adopted"
        assert rows["dec-1"][cols.index("assign_score")] == 1.0
        assert rows["dec-1"][cols.index("outcome_normalized")] == "moratorium"
        # #4191: occurred_at is the meeting date, not bronze extraction / curated seed clock.
        assert rows["dec-1"][cols.index("occurred_at")].date().isoformat() == "2026-05-20"
        # Non-colliding bronze row dec-2 kept intact (outcome) with meeting date.
        assert rows["dec-2"][cols.index("outcome_raw")] == "Approved"
        assert rows["dec-2"][cols.index("outcome_normalized")] == "approved"
        assert rows["dec-2"][cols.index("occurred_at")].date().isoformat() == "2026-06-01"
    finally:
        conn.close()
