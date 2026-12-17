"""#3167: topic_place_reading has rows only for topics Pass 2 asks questions about (topic_question).

A vote filed under a topic with no question (Local taxation, 100132) used to make an 'all' row with meetings_read,
which reads as measured when nothing was asked. The model's own SQL is rendered over temp tables.
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/topic_place_reading.sql"

ASKED = 100120  # a topic with a question in topic_question
NOT_ASKED = 100132  # Local taxation: no question


def _render_model() -> str:
    raw = re.sub(
        r"\A\s*\{\{\s*config\(.*?\)\s*\}\}",
        "",
        MODEL_SQL.read_text(encoding="utf-8"),
        flags=re.DOTALL,
    )
    return jinja2.Environment().from_string(raw).render(ref=lambda name: f"tmp_{name}")


@pytest.mark.db
def test_vote_under_a_topic_with_no_question_makes_no_row(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                CREATE TEMP TABLE tmp_meeting_reading (
                    video_id text, prompt_version text, jurisdiction_id text, loaded_at timestamptz,
                    is_public_meeting boolean
                );
                INSERT INTO tmp_meeting_reading VALUES
                    ('v1', 'p1', 'j_city', '2026-12-10', true),
                    ('v2', 'p1', 'j_city', '2026-12-10', true);
                CREATE TEMP TABLE tmp_meeting_reading_side (
                    topic_id integer, proposition_slug text, video_id text, prompt_version text,
                    speaker_label text, speaker_group text, side text, speaker_meeting_label text
                );
                CREATE TEMP TABLE tmp_topic_question (topic_id integer, proposition_slug text);
                INSERT INTO tmp_topic_question VALUES ({ASKED}, 'asked.q1');
                CREATE TEMP TABLE tmp_meeting_reading_vote (
                    topic_id integer, video_id text, prompt_version text, derived_outcome text
                );
                INSERT INTO tmp_meeting_reading_vote VALUES
                    ({NOT_ASKED}, 'v1', 'p1', 'passed'), ({NOT_ASKED}, 'v2', 'p1', 'failed'),
                    ({ASKED}, 'v1', 'p1', 'passed');
                CREATE TEMP TABLE tmp_topic_place_meeting (topic_id integer, jurisdiction_id text, meetings integer);
                -- #3165: meetings_read counts read meetings the keyword linker ties to the topic; none needed here.
                CREATE TEMP TABLE tmp_topic_transcript_link (topic_id integer, video_id text);
                -- #3294: Open Publica data-center comments and meeting-date dedup sources; empty in this fixture.
                CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, query_id text);
                CREATE TEMP TABLE tmp_meeting_source_map (source_id text, meeting_date date);
                CREATE TEMP TABLE tmp_int_recorded_meeting (video_id text, meeting_date date);
                CREATE TEMP TABLE tmp_data_center_openpublica_comment (
                    data_center_openpublica_comment_id text, meeting_id text, jurisdiction_id text,
                    meeting_date date, side text
                );
                CREATE TEMP TABLE tmp_meeting_openpublica (meeting_id text, video_id text);
                -- #3933: Open Publica comments read against the topic's own questions; empty in this fixture.
                CREATE TEMP TABLE tmp_openpublica_comment_question_side (
                    openpublica_meeting_comment_id text, proposition_slug text, topic_id integer, video_id text,
                    jurisdiction_id text, side text
                );
                CREATE TEMP TABLE tmp_recorded_meeting_year (jurisdiction_id text, recorded_meetings integer);
                INSERT INTO tmp_recorded_meeting_year VALUES ('j_city', 30);
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, state_code text, state_name text, name text, display_name text,
                    jurisdiction_type text, geoid text, county_name text, latitude double precision,
                    longitude double precision
                );
                INSERT INTO tmp_jurisdictions VALUES
                    ('j_city', 'AL', 'Alabama', 'Auburn', 'Auburn', 'city', NULL, NULL, 32.6, -85.5);
                """
            )
            cur.execute(_render_model())
            cols = [d.name for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        topics = {r["topic_id"] for r in rows}
        # a vote alone does not make a row for a topic nobody asked about
        assert NOT_ASKED not in topics
        asked = [r for r in rows if r["topic_id"] == ASKED]
        assert len(asked) == 1 and asked[0]["proposition_slug"] == "all"
        # #3165: meetings_read counts only the read meetings on the topic, here v1 (its vote on the asked topic)
        assert asked[0]["votes_passed"] == 1 and asked[0]["meetings_read"] == 1
    finally:
        conn.close()
