"""Regression tests (#1241): int_transcript_keyword_topic excludes recordings Jev
screened as non-public meetings (government_other, not_government) while keeping
government_meeting, town_hall, and unscreened recordings."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_transcript_keyword_topic.sql"
MACRO_SQL = REPO_ROOT / "dbt_project/macros/is_student_event.sql"


def _render_model() -> str:
    env = jinja2.Environment()
    macro_mod = env.from_string(MACRO_SQL.read_text(encoding="utf-8")).module
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return env.from_string(raw).render(
        ref=lambda name: f"tmp_{name}",
        is_student_event_sql=macro_mod.is_student_event_sql,
    )


@pytest.mark.db
def test_int_transcript_keyword_topic_excludes_non_public_meetings(seeded_db: str) -> None:
    """Media briefings (government_other), podcasts (not_government), and non-governing
    school/student events (#2021) drop out of topic counts; government_meeting, town_hall,
    school board meetings, and unscreened videos stay."""
    sql = _render_model()
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_civicsearch_topic (
                    topic_id integer,
                    name text,
                    source text,
                    keyword_stats jsonb
                );
                INSERT INTO tmp_civicsearch_topic VALUES
                    (100005, 'Guns', 'curated', '["firearms", "gun control"]'::jsonb);

                CREATE TEMP TABLE tmp_event_documents (
                    video_id text,
                    document_type text,
                    event_title text,
                    jurisdiction_type text,
                    state_code text,
                    jurisdiction_name text,
                    content_length integer,
                    content_tsv tsvector
                );
                INSERT INTO tmp_event_documents VALUES
                    ('v_meeting',   'transcript', 'Calera City Council Regular Meeting', 'municipality', 'AL', 'Calera',     500, to_tsvector('english', 'ordinance on firearms')),
                    ('v_townhall',  'transcript', 'Auburn Town Hall',                    'municipality', 'AL', 'Auburn',     500, to_tsvector('english', 'town hall on gun control')),
                    ('v_unscreened','transcript', 'Tuscaloosa School Board Meeting',     'school_district', 'AL', 'Tuscaloosa', 500, to_tsvector('english', 'council discusses firearms')),
                    ('v_briefing',  'transcript', 'Mayor Media Briefing',                'municipality', 'AL', 'Montgomery', 500, to_tsvector('english', 'mayor media briefing mentions firearms')),
                    ('v_podcast',   'transcript', 'Athens Weekly Interview',             'municipality', 'AL', 'Athens',     500, to_tsvector('english', 'podcast interview about firearms')),
                    ('v_banquet',   'transcript', 'Hampton City Schools - Academic Excellence Banquet', 'municipality', 'VA', 'Hampton', 500, to_tsvector('english', 'banquet mentions firearms'));

                CREATE TEMP TABLE tmp_stg_jev__video_meeting_kind (
                    video_id text,
                    meeting_kind text
                );
                INSERT INTO tmp_stg_jev__video_meeting_kind VALUES
                    ('v_meeting',  'government_meeting'),
                    ('v_townhall', 'town_hall'),
                    ('v_briefing', 'government_other'),
                    ('v_podcast',  'not_government');
                """
            )
            cur.execute(sql)
            kept = {r[0] for r in cur.fetchall()}

        assert kept == {"v_meeting", "v_townhall", "v_unscreened"}
    finally:
        conn.close()
