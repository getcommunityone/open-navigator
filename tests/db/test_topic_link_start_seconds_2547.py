"""#2547: topic_transcript_link.start_seconds is where the topic first comes up in the timed captions."""
from __future__ import annotations

import json

import psycopg2
import pytest
from test_topic_transcript_link_passages_1915 import _render_model

TEXT = "Good evening. Next item is the business license fee for food trucks. Any comment?"
CUES_ONE = [{"start": 3.5, "text": "Good evening."}, {"start": 61.0, "text": "Next item is the business license fee"},
            {"start": 64.0, "text": "for food trucks. Any comment?"}]
# The phrase splits across two captions: "... the business" / "license fee ...".
CUES_SPLIT = [{"start": 3.5, "text": "Good evening. Next item is the business"},
              {"start": 7.25, "text": "license fee for food trucks. Any comment?"}]


@pytest.mark.db
def test_start_seconds_comes_from_the_timed_caption_or_is_null(seeded_db: str) -> None:
    sql = _render_model()
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, source text, keyword_stats jsonb);
                INSERT INTO tmp_civicsearch_topic VALUES (100123, 'curated', '["business license"]'::jsonb);
                CREATE TEMP TABLE tmp_int_transcript_keyword_topic (
                    topic_id text, video_id text, state_code text, jurisdiction_name text, n_phrase_hits integer,
                    _scanned_at timestamptz DEFAULT now()
                );
                INSERT INTO tmp_int_transcript_keyword_topic VALUES
                    ('100123', 'v_timed', 'OH', 'Dayton', 1), ('100123', 'v_split', 'OH', 'Dayton', 1),
                    ('100123', 'v_untimed', 'OH', 'Dayton', 1);
                CREATE TEMP TABLE tmp_stg_openpublica__transcript (meeting_id text, segments jsonb);
                CREATE TEMP TABLE tmp_event_documents (
                    video_id text, document_type text, content text, content_length integer, content_tsv tsvector,
                    event_title text, event_date date, state_code text, state text, city text,
                    jurisdiction_name text, video_url text, segments jsonb
                );
                """
            )
            for vid, cues in (("v_timed", CUES_ONE), ("v_split", CUES_SPLIT), ("v_untimed", None)):
                cur.execute(
                    "INSERT INTO tmp_event_documents VALUES (%s, 'transcript', %s, %s, to_tsvector('english', %s),"
                    " 'Council', '2026-04-15', 'OH', 'Ohio', 'Dayton', 'Dayton', %s, %s)",
                    (vid, TEXT, len(TEXT), TEXT, f"https://www.youtube.com/watch?v={vid}",
                     json.dumps(cues) if cues else None),
                )
            cur.execute(sql)
            cols = [d.name for d in cur.description]
            got = {r[cols.index("video_id")]: r[cols.index("start_seconds")] for r in cur.fetchall()}
        assert float(got["v_timed"]) == 61.0  # the caption that says "business license"
        assert float(got["v_split"]) == 3.5  # the phrase starts in the first of two captions
        assert got["v_untimed"] is None  # no timings: nothing guessed
    finally:
        conn.close()
