"""#3933: Open Publica comments read against a topic's own questions count at the question's row and the topic's row.

The model's own SQL is rendered over temp tables.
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
def test_openpublica_sides_count_once_per_question_and_once_for_the_topic(seeded_db: str) -> None:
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
                    ({TOPIC}, 'e.ballpark', 'v1', 'p1', 'S1', 'public', 'for'),
                    ({TOPIC}, 'e.ballpark', 'v1', 'p1', 'S2', 'official', 'for');
                CREATE TEMP TABLE tmp_topic_question (topic_id integer, proposition_slug text);
                INSERT INTO tmp_topic_question VALUES ({TOPIC}, 'e.ballpark'), ({TOPIC}, 'e.pickleball'), (1, 'd.siting'), (1, 'd.incentive');
                CREATE TEMP TABLE tmp_meeting_reading_vote (
                    topic_id integer, video_id text, prompt_version text, derived_outcome text
                );
                CREATE TEMP TABLE tmp_topic_place_meeting (topic_id integer, jurisdiction_id text, meetings integer);
                INSERT INTO tmp_topic_place_meeting VALUES ({TOPIC}, 'j_town', 2);
                CREATE TEMP TABLE tmp_topic_transcript_link (topic_id integer, video_id text);
                INSERT INTO tmp_topic_transcript_link VALUES ({TOPIC}, 'openpublica:m2'), ({TOPIC}, 'openpublica:m4');
                CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, query_id text);
                INSERT INTO tmp_civicsearch_topic VALUES ({TOPIC}, 'entertainment'), (1, 'data-centers');
                CREATE TEMP TABLE tmp_meeting_source_map (source_id text, meeting_date date);
                CREATE TEMP TABLE tmp_int_recorded_meeting (video_id text, meeting_date date);
                CREATE TEMP TABLE tmp_data_center_openpublica_comment (
                    data_center_openpublica_comment_id text, meeting_id text, jurisdiction_id text,
                    meeting_date date, side text
                );
                CREATE TEMP TABLE tmp_meeting_openpublica (meeting_id text, video_id text);
                -- #4133: data centers. c8 is for the site and against the tax break, so #4040 gives it no side
                INSERT INTO tmp_meeting_openpublica VALUES ('m7', NULL), ('m8', NULL);
                INSERT INTO tmp_data_center_openpublica_comment VALUES
                    ('c7', 'm7', 'j_dc', '2026-03-01', 'for'), ('c8', 'm8', 'j_dc', '2026-04-01', NULL);
                CREATE TEMP TABLE tmp_openpublica_comment_question_side (
                    openpublica_meeting_comment_id text, proposition_slug text, topic_id integer, video_id text,
                    jurisdiction_id text, side text
                );
                INSERT INTO tmp_openpublica_comment_question_side VALUES
                    -- the city, beside its own read meeting: one resident for both
                    ('c1', 'e.ballpark', {TOPIC}, 'openpublica:m1', 'j_city', 'for'),
                    ('c1', 'e.pickleball', {TOPIC}, 'openpublica:m1', 'j_city', 'for'),
                    -- the town: a comment with speakers on both sides, and one against
                    ('c2', 'e.pickleball', {TOPIC}, 'openpublica:m2', 'j_town', 'mixed'),
                    ('c3', 'e.pickleball', {TOPIC}, 'openpublica:m3', 'j_town', 'against'),
                    ('c3', 'e.ballpark', {TOPIC}, 'openpublica:m3', 'j_town', 'none'),
                    -- read and on the topic, with no side
                    ('c4', 'e.ballpark', {TOPIC}, 'openpublica:m4', 'j_town', 'none'),
                    -- read, but the meeting isn't on the topic and nobody took a side
                    ('c5', 'e.ballpark', {TOPIC}, 'openpublica:m5', 'j_town', 'none'),
                    -- no government on file: can't be placed
                    ('c6', 'e.ballpark', {TOPIC}, 'openpublica:m6', NULL, 'for'),
                    ('c7', 'd.siting', 1, 'openpublica:m7', 'j_dc', 'for'),
                    ('c8', 'd.siting', 1, 'openpublica:m8', 'j_dc', 'for'),
                    ('c8', 'd.incentive', 1, 'openpublica:m8', 'j_dc', 'against');
                CREATE TEMP TABLE tmp_recorded_meeting_year (jurisdiction_id text, recorded_meetings integer);
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text, state_code text, state_name text, name text, display_name text,
                    jurisdiction_type text, geoid text, county_name text, latitude double precision,
                    longitude double precision
                );
                INSERT INTO tmp_jurisdictions VALUES
                    ('j_city', 'AL', 'Alabama', 'Auburn', 'Auburn', 'city', NULL, NULL, 32.6, -85.5),
                    ('j_town', 'OH', 'Ohio', 'Hudson', 'Hudson', 'town', NULL, NULL, 41.2, -81.4),
                    ('j_dc', 'VA', 'Virginia', 'Ashburn', 'Ashburn', 'town', NULL, NULL, 39.0, -77.5);
                """
            )
            cur.execute(_render_model())
            cols = [d.name for d in cur.description]
            found = [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()
    rows = {(r["jurisdiction_id"], r["proposition_slug"]): r for r in found}
    assert len(rows) == len(found)

    def counts(key):
        r = rows[key]
        return (r["speakers_public_for"], r["speakers_public_against"], r["meetings_public_for"],
                r["meetings_public_against"], r["meetings_public_mixed"], r["speakers_source"])

    assert counts(("j_city", "e.ballpark")) == (2, 0, 2, 0, 0, "both")
    # the city has its own read meeting, so its row is 'both' although only Open Publica has a side here
    assert counts(("j_city", "e.pickleball")) == (1, 0, 1, 0, 0, "both")
    # c1 took a side on two questions and counts once for the topic
    assert counts(("j_city", "all")) == (2, 0, 2, 0, 0, "both")
    assert rows[("j_city", "all")]["speakers_official_for"] == 1
    assert rows[("j_city", "all")]["meetings_read"] == 2

    assert counts(("j_town", "e.pickleball")) == (1, 2, 0, 1, 1, "openpublica")
    assert ("j_town", "e.ballpark") not in rows
    town = rows[("j_town", "all")]
    # m2, m3 and m4 are on the topic and were read; m5 isn't on it. m3 isn't among the 2 the keyword linker found.
    assert (town["meetings_read"], town["meetings_discussed"]) == (3, 3)
    assert town["meetings_read"] <= town["meetings_discussed"]

    # data centers (#4133): each question shows its own sides, and the topic's row keeps #4040's one side per comment
    assert counts(("j_dc", "d.siting")) == (2, 0, 2, 0, 0, "openpublica")
    assert counts(("j_dc", "d.incentive")) == (0, 1, 0, 1, 0, "openpublica")
    assert counts(("j_dc", "all")) == (1, 0, 1, 0, 0, "openpublica")
