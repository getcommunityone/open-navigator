"""#5155: the question maps count found meetings from topic_meeting, not from the stale topic_place_meeting."""
from __future__ import annotations

import re

import psycopg2

from api.routes import topic_question_readings as tqr

SETUP = """
CREATE TEMP TABLE topic_meeting (topic_id integer, meeting_key text, state_code text);
CREATE TEMP TABLE meeting_video_jurisdiction (video_id text, jurisdiction_id text, state_code text);
CREATE TEMP TABLE jurisdictions (jurisdiction_id text, state_code text, jurisdiction_type text, geoid text,
                                 latitude double precision, longitude double precision);
CREATE TEMP TABLE topic_place_reading (topic_id integer, jurisdiction_id text, state_code text, jurisdiction_type text,
                                       geoid text, proposition_slug text, meetings_discussed integer);
INSERT INTO jurisdictions VALUES
    ('town_a', 'AL', 'city', '0100001', 33.1, -87.1),
    ('town_b', 'AL', 'city', '0100002', 33.2, -87.2),
    ('town_c', 'AL', 'city', '0100003', 33.3, -87.3),
    ('no_point', 'AL', 'city', '0100004', NULL, NULL),
    ('ga_town', 'GA', 'city', '1300001', 33.4, -84.4);
INSERT INTO meeting_video_jurisdiction VALUES
    ('a1', 'town_a', 'AL'), ('a2', 'town_a', 'AL'), ('a3', 'town_a', 'AL'), ('b1', 'town_b', 'AL'),
    ('n1', 'no_point', 'AL'), ('g1', 'ga_town', 'GA'), ('x1', 'ga_town', 'GA');
INSERT INTO topic_meeting VALUES
    (7, 'a1', 'AL'), (7, 'a2', 'AL'), (7, 'a3', 'AL'),  -- three at town_a, whose reading was made when it had two
    (7, 'b1', 'AL'),                                    -- town_b: its reading found four
    (7, 'n1', 'AL'),                                    -- a place no map can draw
    (7, 'g1', 'GA'),
    (7, 'x1', 'AL'),                                    -- filed under another state's government
    (7, 'u1', 'AL'),                                    -- no government
    (8, 'a1', 'AL');                                    -- another topic
INSERT INTO topic_place_reading VALUES
    (7, 'town_a', 'AL', 'city', '0100001', 'all', 2),
    (7, 'town_b', 'AL', 'city', '0100002', 'all', 4),
    (7, 'town_c', 'AL', 'city', '0100003', 'all', 1),
    (7, 'town_c', 'AL', 'city', '0100003', 'a-question', 9),
    (8, 'town_b', 'AL', 'city', '0100002', 'all', 9);
"""


def _run(seeded_db: str, sql: str, state: str | None) -> list[tuple]:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.execute(re.sub(r"\$(\d)", r"%(p\1)s", sql), {"p1": 7, "p2": state})
            return cur.fetchall()
    finally:
        conn.close()


def test_found_counts_follow_topic_meeting_per_government(seeded_db):
    rows = dict(_run(seeded_db, f"SELECT jurisdiction_id, meetings FROM {tqr._FOUND_PLACES} p", "AL"))
    # town_a: the live 3, not the reading's older 2. town_b keeps the 4 its reading found. town_c was only read.
    assert rows == {"town_a": 3, "town_b": 4, "town_c": 1}


def test_found_total_covers_the_scope(seeded_db):
    assert _run(seeded_db, tqr._FOUND_SQL, "AL") == [(8,)]
    assert _run(seeded_db, tqr._FOUND_SQL, None) == [(9,)]


def test_no_count_is_read_from_the_table_no_job_rebuilds():
    for sql in (tqr._AREAS_SQL, tqr._FOUND_SQL):
        assert "topic_place_meeting" not in sql
