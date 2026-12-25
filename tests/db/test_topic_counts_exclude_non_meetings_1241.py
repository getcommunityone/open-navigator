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
PHRASE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_topic_phrase.sql"


def _phrase_view() -> str:
    """int_topic_phrase (#2683) as a temp view over tmp_civicsearch_topic, so later topic inserts show up in it."""
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", PHRASE_SQL.read_text(encoding="utf-8"), flags=re.S)
    return "CREATE TEMP VIEW tmp_int_topic_phrase AS " + jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}"
    )


def _render_model() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    # The model is incremental since #2510; render its full (first-build) path.
    return jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: False,
        var=lambda _name, default=None: default,
        run_started_at="2026-12-08 00:00:00+00",
        this="tmp_this",
    )


def _kept(seeded_db: str, rule_min_hits: int | None = None) -> set[str]:
    sql = _render_model()
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_civicsearch_topic (
                    topic_id integer,
                    name text,
                    query_id text,
                    source text,
                    keyword_stats jsonb
                );
                INSERT INTO tmp_civicsearch_topic VALUES
                    (100005, 'Guns', 'guns', 'curated', '["firearms", "gun control"]'::jsonb);

                CREATE TEMP TABLE tmp_int_topic_keyword_hash (topic_id text, topic_keyword_hash text);
                INSERT INTO tmp_int_topic_keyword_hash VALUES ('100005', 'h1');

                CREATE TEMP TABLE tmp_curated_topic_link_rule (
                    query_id text,
                    min_phrase_hits integer
                );

                CREATE TEMP TABLE tmp_event_documents (
                    video_id text,
                    document_type text,
                    state_code text,
                    jurisdiction_name text,
                    content_length integer,
                    content_tsv tsvector,
                    created_at timestamp DEFAULT '2026-01-01',
                    event_document_id text DEFAULT md5(random()::text),
                    content text DEFAULT ''
                );
                INSERT INTO tmp_event_documents VALUES
                    ('v_meeting',   'transcript', 'AL', 'Calera',     500, to_tsvector('english', 'ordinance on firearms')),
                    ('v_townhall',  'transcript', 'AL', 'Auburn',     500, to_tsvector('english', 'town hall on gun control')),
                    ('v_unscreened','transcript', 'AL', 'Tuscaloosa', 500, to_tsvector('english', 'council discusses firearms')),
                    ('v_briefing',  'transcript', 'AL', 'Montgomery', 500, to_tsvector('english', 'mayor media briefing mentions firearms')),
                    ('v_podcast',   'transcript', 'AL', 'Athens',     500, to_tsvector('english', 'podcast interview about firearms'));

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
            cur.execute(_phrase_view())
            if rule_min_hits is not None:
                cur.execute("INSERT INTO tmp_curated_topic_link_rule VALUES ('guns', %s)", (rule_min_hits,))
            cur.execute(sql)
            return {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


@pytest.mark.db
def test_int_transcript_keyword_topic_excludes_non_public_meetings(seeded_db: str) -> None:
    """Media briefings (government_other) and podcasts (not_government) drop out of
    topic counts; government_meeting, town_hall, and unscreened videos stay."""
    assert _kept(seeded_db) == {"v_meeting", "v_townhall", "v_unscreened"}


@pytest.mark.db
def test_curated_topic_link_rule_requires_more_phrases(seeded_db: str) -> None:
    """#2447: with a rule of 2, a transcript matching only one of the topic's phrases no longer counts."""
    assert _kept(seeded_db, rule_min_hits=2) == set()
