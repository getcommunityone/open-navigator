"""Regression tests (#1305): virtual plant tours, media briefings, and screened
non-meetings never carry an active council/board outcome_group in topic_meeting_lean."""
from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/topic_meeting_lean.sql"
GUARD_SQL = REPO_ROOT / "dbt_project/tests/assert_topic_meeting_lean_no_non_meeting_outcome.sql"


def _render(path: Path) -> str:
    return jinja2.Environment().from_string(path.read_text(encoding="utf-8")).render(
        ref=lambda name: f"tmp_{name}"
    )


@pytest.mark.db
def test_topic_meeting_lean_drops_outcome_group_for_tours_and_non_meetings(seeded_db: str) -> None:
    """Fayette County's virtual water plant tours and unscreened briefings get
    outcome_group=NULL and official_action='none', while real meetings keep their vote."""
    model_sql = _render(MODEL_SQL)
    guard_sql = _render(GUARD_SQL)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_stg_jev__transcript_topic_lean (
                    video_id text,
                    topic_id integer,
                    topic_slug text,
                    public_lean_label text,
                    public_lean_probabilities jsonb,
                    official_lean_label text,
                    official_lean_probabilities jsonb,
                    outcome text,
                    outcome_p numeric,
                    question_version text,
                    screened_at timestamptz,
                    is_current_question_version boolean
                );
                INSERT INTO tmp_stg_jev__transcript_topic_lean VALUES
                    ('YBvw3LWj3ZA', 100002, 'water-fluoridation', 'did_not_speak', '{"did_not_speak": 0.95}',
                     'did_not_speak', '{"did_not_speak": 0.95}', 'voted_to_keep_or_start', 0.76, '5a7828a925fd', now(), true),
                    ('fJEqhbFlzDQ', 100002, 'water-fluoridation', 'did_not_speak', '{"did_not_speak": 0.95}',
                     'did_not_speak', '{"did_not_speak": 0.95}', 'voted_to_keep_or_start', 0.81, '5a7828a925fd', now(), true),
                    ('-y7nI-trB4k', 100005, 'guns', 'did_not_speak', '{"did_not_speak": 0.9}',
                     'did_not_speak', '{"did_not_speak": 0.9}', 'advanced', 0.73, '48468cc5296e', now(), true),
                    ('v_screened_other', 100003, 'short-term-rentals', 'did_not_speak', '{"did_not_speak": 0.9}',
                     'did_not_speak', '{"did_not_speak": 0.9}', 'advanced', 0.90, '357daa1ae513', now(), true),
                    ('v_real_meeting', 100002, 'water-fluoridation', 'did_not_speak', '{"did_not_speak": 0.9}',
                     'did_not_speak', '{"did_not_speak": 0.9}', 'voted_to_keep_or_start', 0.88, '5a7828a925fd', now(), true),
                    ('v_council_tour', 100002, 'water-fluoridation', 'did_not_speak', '{"did_not_speak": 0.9}',
                     'did_not_speak', '{"did_not_speak": 0.9}', 'voted_to_keep_or_start', 0.85, '5a7828a925fd', now(), true);

                CREATE TEMP TABLE tmp_topic_transcript_link (
                    topic_id integer,
                    video_id text,
                    state_code text,
                    state text,
                    jurisdiction_name text,
                    event_date date,
                    event_title text
                );
                INSERT INTO tmp_topic_transcript_link VALUES
                    (100002, 'YBvw3LWj3ZA', 'GA', 'Georgia', 'Fayette County', '2025-12-03',
                     'Virtual Tour Crosstown Water Treatment Plant'),
                    (100002, 'fJEqhbFlzDQ', 'GA', 'Georgia', 'Fayette County', '2025-12-03',
                     'Virtual Tour South Fayette Water Treatment Plant'),
                    (100005, '-y7nI-trB4k', 'AL', 'Alabama', 'Montgomery', '2025-04-01',
                     'Mayor Reed Media Briefing (April 1, 2025)'),
                    (100003, 'v_screened_other', 'VA', 'Virginia', 'Loudoun County', '2025-05-01',
                     'Operating a short-term residential rental in Loudoun County'),
                    (100002, 'v_real_meeting', 'GA', 'Georgia', 'Fayette County', '2025-11-10',
                     'Board of Commissioners Regular Meeting'),
                    (100002, 'v_council_tour', 'GA', 'Georgia', 'Peachtree City', '2025-11-12',
                     'City Council Meeting - Virtual Tour Update');

                CREATE TEMP TABLE tmp_stg_jev__video_meeting_kind (
                    video_id text,
                    meeting_kind text
                );
                INSERT INTO tmp_stg_jev__video_meeting_kind VALUES
                    ('v_screened_other', 'government_other'),
                    ('v_real_meeting', 'government_meeting');

                CREATE TEMP TABLE tmp_event_youtube_with_jurisdiction (
                    video_id text,
                    jurisdiction_id text
                );
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text
                );
                -- #2929: the model reads Open Publica meetings too; none here.
                CREATE TEMP TABLE tmp_meeting_openpublica (
                    meeting_id text, video_id text, jurisdiction_id text, jurisdiction_name text,
                    state_code text, state_name text, title text, meeting_date date, video_url text, source_url text
                );
                """
            )
            cur.execute(f"CREATE TEMP TABLE tmp_topic_meeting_lean AS {model_sql}")
            cur.execute("SELECT video_id, outcome_group, official_action FROM tmp_topic_meeting_lean")
            rows = {r[0]: (r[1], r[2]) for r in cur.fetchall()}

            assert rows["YBvw3LWj3ZA"] == (None, "none")
            assert rows["fJEqhbFlzDQ"] == (None, "none")
            assert rows["-y7nI-trB4k"] == (None, "none")
            assert rows["v_screened_other"] == (None, "none")
            assert rows["v_real_meeting"] == ("advanced", "for")
            assert rows["v_council_tour"] == ("advanced", "for")

            cur.execute(guard_sql)
            assert cur.fetchall() == []
    finally:
        conn.close()
