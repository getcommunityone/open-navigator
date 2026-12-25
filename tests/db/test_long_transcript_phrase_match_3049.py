"""#3049: int_transcript_keyword_topic matches multi-word phrases after word 16,383 of a long transcript."""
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
    raw = re.sub(r"\A\s*\{\{\s*config\(.*?\)\s*\}\}", "", PHRASE_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    return "CREATE TEMP VIEW tmp_int_topic_phrase AS " + jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}"
    )


def _render_model(incremental: bool = False) -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    return jinja2.Environment().from_string(raw).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: incremental,
        var=lambda _name, default=None: default,
        execute=False,
        run_started_at="2026-12-15 00:00:00+00",
        this="tmp_this",
    )


@pytest.mark.db
def test_long_transcript_phrase_after_word_16383_links_without_false_positives(seeded_db: str) -> None:
    """#3049: a >17,000-word transcript with 'data center' only at the end links to topic 100001,
    while a >17,000-word transcript with non-adjacent 'data' and 'center' does not."""
    # >17,000 words of filler (>100k chars) pushes trailing words past Postgres's 16,383 tsvector position cap.
    filler = " ".join(["council"] * 17200)
    late_phrase_text = f"{filler} proposed data center zoning ordinance"
    non_adjacent_text = f"annual budget data review {filler} community recreation center"
    hyphen_phrase_text = f"{filler} new short-term rental permit rules"

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            # Prove Postgres phraseto_tsquery itself fails on late_phrase_text due to the 16,383 position cap.
            cur.execute(
                "SELECT to_tsvector('english', %s) @@ phraseto_tsquery('english', 'data center')",
                (late_phrase_text,),
            )
            assert cur.fetchone()[0] is False

            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_civicsearch_topic (
                    topic_id integer, name text, query_id text, source text, keyword_stats jsonb
                );
                INSERT INTO tmp_civicsearch_topic VALUES
                    (100001, 'Data centers', 'data-centers', 'curated', '["data center", "data centers"]'::jsonb),
                    (100003, 'Short-term rentals', 'short-term-rentals', 'curated', '["short term rental"]'::jsonb);

                CREATE TEMP TABLE tmp_curated_topic_link_rule (query_id text, min_phrase_hits integer);
                CREATE TEMP TABLE tmp_int_topic_keyword_hash (topic_id text, topic_keyword_hash text);
                INSERT INTO tmp_int_topic_keyword_hash VALUES ('100001', 'h1'), ('100003', 'h2');
                CREATE TEMP TABLE tmp_stg_jev__video_meeting_kind (video_id text, meeting_kind text);

                CREATE TEMP TABLE tmp_event_documents (
                    video_id text,
                    document_type text,
                    state_code text,
                    jurisdiction_name text,
                    content_length integer,
                    content_tsv tsvector,
                    created_at timestamp DEFAULT '2026-12-10',
                    event_document_id text,
                    content text
                );
                """
            )
            for idx, (vid, txt) in enumerate(
                [
                    ("v_late_phrase", late_phrase_text),
                    ("v_non_adjacent", non_adjacent_text),
                    ("v_hyphen_late", hyphen_phrase_text),
                ],
                start=1,
            ):
                cur.execute(
                    """
                    INSERT INTO tmp_event_documents
                        (video_id, document_type, state_code, jurisdiction_name, content_length, content_tsv, event_document_id, content)
                    VALUES (%s, 'transcript', 'AL', 'Auburn', %s, to_tsvector('english', %s), %s, %s)
                    """,
                    (vid, len(txt), txt, f"doc_{idx}", txt),
                )

            cur.execute(_phrase_view())
            cur.execute(_render_model(incremental=False))
            got = {(r[0], r[1]) for r in cur.fetchall()}

            assert ("v_late_phrase", "100001") in got
            assert ("v_hyphen_late", "100003") in got
            assert ("v_non_adjacent", "100001") not in got
    finally:
        conn.close()
