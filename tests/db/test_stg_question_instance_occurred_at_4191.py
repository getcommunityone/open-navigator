"""#4191: stg_question_instance.occurred_at is the meeting date, not extraction time."""

from __future__ import annotations

from datetime import date, datetime, timezone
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
def test_local_decision_occurred_at_is_meeting_date_not_extraction(seeded_db: str) -> None:
    """A decision extracted months after its meeting must surface the meeting day."""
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

                -- Extraction (bronze occurred_at) is 2026-12-01; meeting was 2025-03-15.
                INSERT INTO tmp_bronze_question_instance VALUES
                    (md5('local_decision|dec-late|q1'), 'q1', 'local_decision', 'dec-late',
                     'AL', 'Auburn', 'Auburn', 'Approved',
                     '2026-12-01 18:00:00+00', NULL, 0.91),
                    (md5('state_bill|bill-1|q1'), 'q1', 'state_bill', 'bill-1',
                     'AL', 'AL', NULL, 'Signed by Governor',
                     '2025-06-10 00:00:00+00', '2025rs', 0.88);

                INSERT INTO tmp_event_meeting VALUES
                    (42, '2025-03-15', NULL);

                INSERT INTO tmp_event_decision VALUES
                    ('dec-late', 42, 'Data center approved', 'The council approved the site.',
                     '2026-12-01 18:00:00+00');
                """
            )
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            rows = {r[cols.index("source_id")]: r for r in cur.fetchall()}

        occurred_idx = cols.index("occurred_at")
        local_at = rows["dec-late"][occurred_idx]
        bill_at = rows["bill-1"][occurred_idx]

        assert local_at is not None
        local_day = local_at.date() if hasattr(local_at, "date") else date.fromisoformat(str(local_at)[:10])
        assert local_day == date(2025, 3, 15), f"expected meeting date, got {local_at}"

        # State bills keep the bronze latest-action timestamp (no meeting join).
        assert bill_at is not None
        bill_day = bill_at.date() if hasattr(bill_at, "date") else date.fromisoformat(str(bill_at)[:10])
        assert bill_day == date(2025, 6, 10)
    finally:
        conn.close()


@pytest.mark.db
def test_local_decision_falls_back_to_bronze_when_meeting_date_missing(seeded_db: str) -> None:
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

                INSERT INTO tmp_bronze_question_instance VALUES
                    (md5('local_decision|dec-orphan|q1'), 'q1', 'local_decision', 'dec-orphan',
                     'GA', 'Camden County', NULL, 'Denied',
                     '2026-11-20 12:00:00+00', NULL, 0.7);

                -- Decision exists but meeting has no usable date.
                INSERT INTO tmp_event_meeting VALUES (7, 'unknown', '');
                INSERT INTO tmp_event_decision VALUES
                    ('dec-orphan', 7, 'Denied', 'Denied the request.', '2026-11-20 12:00:00+00');
                """
            )
            cur.execute(sql)
            cols = [d[0] for d in cur.description]
            row = next(r for r in cur.fetchall() if r[cols.index("source_id")] == "dec-orphan")
            occurred = row[cols.index("occurred_at")]

        assert occurred is not None
        assert occurred == datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc) or (
            hasattr(occurred, "astimezone")
            and occurred.astimezone(timezone.utc).replace(tzinfo=timezone.utc)
            == datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
        )
    finally:
        conn.close()
