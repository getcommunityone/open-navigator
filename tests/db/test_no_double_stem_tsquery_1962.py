"""Regression tests (#1962): topic_upcoming, int_meeting_cause, and
int_meeting_topic_civicsearch cast their aggregated phraseto_tsquery /
plainto_tsquery fragments directly via ::tsquery rather than re-stemming with
to_tsquery('english', ...)."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TOPIC_UPCOMING_SQL = REPO_ROOT / "dbt_project/models/marts/topic_upcoming.sql"
MEETING_CAUSE_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_meeting_cause.sql"
MEETING_TOPIC_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_meeting_topic_civicsearch.sql"


def _strip_comments_and_config(raw: str) -> str:
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    raw = re.sub(r"/\*[\s\S]*?\*/", "", raw)
    raw = re.sub(r"--[^\n]*", "", raw)
    return raw


@pytest.mark.db
def test_int_meeting_topic_civicsearch_does_not_double_stem(seeded_db: str) -> None:
    """Curated phrases whose stems change under double-stemming ('business license',
    'pickleball', 'flock safety') still match transcripts in int_meeting_topic_civicsearch."""
    raw = _strip_comments_and_config(MEETING_TOPIC_SQL.read_text(encoding="utf-8"))
    assert not re.search(r"\bto_tsquery\(", raw)
    sql = jinja2.Environment().from_string(raw).render(ref=lambda name: f"tmp_{name}")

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
                    (100123, 'Business licensing', 'curated', '["business license"]'::jsonb),
                    (100006, 'Pickleball',         'curated', '["pickleball"]'::jsonb),
                    (100004, 'Flock',              'curated', '["flock safety"]'::jsonb);

                CREATE TEMP TABLE tmp_event_meeting (
                    event_meeting_id integer,
                    video_id text
                );
                INSERT INTO tmp_event_meeting VALUES
                    (1, 'v_biz'), (2, 'v_pick'), (3, 'v_flock');

                CREATE TEMP TABLE tmp_event_documents (
                    video_id text,
                    document_type text,
                    content_length integer,
                    content_tsv tsvector
                );
                INSERT INTO tmp_event_documents VALUES
                    ('v_biz',   'transcript', 100, to_tsvector('english', 'annual business license fee')),
                    ('v_pick',  'transcript', 100, to_tsvector('english', 'new pickleball courts')),
                    ('v_flock', 'transcript', 100, to_tsvector('english', 'flock safety camera renewal'));
                """
            )
            cur.execute(sql)
            matched = {(r[0], r[1]) for r in cur.fetchall()}

        assert matched == {(1, 100123), (2, 100006), (3, 100004)}
    finally:
        conn.close()


@pytest.mark.db
def test_topic_upcoming_and_meeting_cause_cast_tsquery_without_restem(seeded_db: str) -> None:
    """topic_upcoming and int_meeting_cause cast aggregated fragments via ::tsquery
    so 'business license', 'pickleball', and 'flock safety' match and highlight."""
    upcoming_raw = _strip_comments_and_config(TOPIC_UPCOMING_SQL.read_text(encoding="utf-8"))
    cause_raw = _strip_comments_and_config(MEETING_CAUSE_SQL.read_text(encoding="utf-8"))
    assert not re.search(r"\bto_tsquery\(", upcoming_raw)
    assert not re.search(r"\bto_tsquery\(", cause_raw)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            for kw, text in (
                ("business license", "Public hearing on annual business license renewal fees."),
                ("pickleball", "Parks board agenda item: new pickleball courts lighting."),
                ("flock safety", "Police department contract with Flock Safety cameras."),
            ):
                cur.execute(
                    """
                    WITH q AS (
                        SELECT ('(' || phraseto_tsquery('english', %s)::text || ')')::tsquery AS tsq
                    )
                    SELECT to_tsvector('english', %s) @@ q.tsq,
                           ts_headline('english', %s, q.tsq, 'StartSel=<mark>, StopSel=</mark>')
                    FROM q
                    """,
                    (kw, text, text),
                )
                matched, hl = cur.fetchone()
                assert matched is True, f"expected match for {kw!r}"
                assert "<mark>" in hl, f"expected <mark> highlight for {kw!r}: {hl!r}"
    finally:
        conn.close()
