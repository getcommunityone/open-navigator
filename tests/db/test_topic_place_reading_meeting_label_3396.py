"""#3396: one person who spoke in two 30-minute slices counts once when the speaker map gave both labels one meeting label.

The model's own SQL is rendered over temp tables (the setup follows test_topic_place_reading_openpublica_questions_3933).
"""

from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/topic_place_reading.sql"
TOPIC = 100146


def _render_model() -> str:
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", MODEL_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    return jinja2.Environment().from_string(raw).render(ref=lambda name: f"tmp_{name}")


@pytest.mark.db
def test_one_person_across_slices_counts_once(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                CREATE TEMP TABLE tmp_meeting_reading (
                    video_id text, prompt_version text, jurisdiction_id text, loaded_at timestamptz, is_public_meeting boolean
                );
                INSERT INTO tmp_meeting_reading VALUES ('v1', 'p1', 'j_city', '2026-12-10', true);
                CREATE TEMP TABLE tmp_meeting_reading_side (
                    topic_id integer, proposition_slug text, video_id text, prompt_version text,
                    speaker_label text, speaker_group text, side text, speaker_meeting_label text
                );
                INSERT INTO tmp_meeting_reading_side VALUES
                    -- one resident heard in slice 1 and slice 3, joined by the speaker map
                    ({TOPIC}, 'e.ballpark', 'v1', 'p1', 's1:S2', 'public', 'for', 'S2'),
                    ({TOPIC}, 'e.ballpark', 'v1', 'p1', 's3:S4', 'public', 'for', 'S2'),
                    -- another resident, no map entry: counts by the slice label as before
                    ({TOPIC}, 'e.ballpark', 'v1', 'p1', 's2:S1', 'public', 'against', NULL);
                CREATE TEMP TABLE tmp_topic_question (topic_id integer, proposition_slug text);
                INSERT INTO tmp_topic_question VALUES ({TOPIC}, 'e.ballpark'), ({TOPIC}, 'e.pickleball');
                CREATE TEMP TABLE tmp_meeting_reading_vote (
                    topic_id integer, video_id text, prompt_version text, derived_outcome text
                );
                CREATE TEMP TABLE tmp_topic_place_meeting (topic_id integer, jurisdiction_id text, meetings integer);
                                CREATE TEMP TABLE tmp_topic_transcript_link (topic_id integer, video_id text);
                                CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, query_id text);
                INSERT INTO tmp_civicsearch_topic VALUES ({TOPIC}, 'entertainment'), (1, 'data-centers');
                CREATE TEMP TABLE tmp_meeting_source_map (source_id text, meeting_date date);
                CREATE TEMP TABLE tmp_int_recorded_meeting (video_id text, meeting_date date);
                CREATE TEMP TABLE tmp_data_center_openpublica_comment (
                    data_center_openpublica_comment_id text, meeting_id text, jurisdiction_id text,
                    meeting_date date, side text
                );
                CREATE TEMP TABLE tmp_meeting_openpublica (meeting_id text, video_id text);
                CREATE TEMP TABLE tmp_openpublica_comment_question_side (
                    openpublica_meeting_comment_id text, proposition_slug text, topic_id integer, video_id text,
                    jurisdiction_id text, side text
                );
                                CREATE TEMP TABLE tmp_recorded_meeting_year (jurisdiction_id text, recorded_meetings integer);
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, state_code text, state_name text, name text, display_name text,
                    jurisdiction_type text, geoid text, county_name text, latitude double precision,
                    longitude double precision
                );
                INSERT INTO tmp_jurisdictions VALUES
                    ('j_city', 'AL', 'Alabama', 'Auburn', 'Auburn', 'city', NULL, NULL, 32.6, -85.5),
                    ('j_town', 'OH', 'Ohio', 'Hudson', 'Hudson', 'town', NULL, NULL, 41.2, -81.4);
                """
            )
            cur.execute(_render_model())
            cols = [d.name for d in cur.description]
            found = [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()
    rows = {(r["jurisdiction_id"], r["proposition_slug"]): r for r in found}
    for key in (("j_city", "e.ballpark"), ("j_city", "all")):
        assert (rows[key]["speakers_public_for"], rows[key]["speakers_public_against"]) == (1, 1), key
