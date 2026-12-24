"""#5193: saved topic quotes lose the caption stamps their cleaned transcript no longer has."""
from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2

MACROS = Path(__file__).resolve().parents[2] / "dbt_project/macros/strip_inline_timestamps.sql"

CLEAN = "sponsors pulley approves a dental provider service agreement between the city"
SETUP = """
create temp table tmp_event_documents (video_id text, document_type text, document_source text, content text);
create temp table tmp_topic_transcript_link (topic_transcript_link_id text primary key, video_id text, evidence_passage text);
"""


def _sync() -> str:
    env = jinja2.Environment()
    env.globals.update(this="tmp_topic_transcript_link", ref=lambda name: f"tmp_{name}")
    return str(env.from_string(MACROS.read_text(encoding="utf-8")).module.topic_quote_stamp_sync())


def test_stamps_leave_quotes_of_cleaned_transcripts_only(seeded_db):
    docs = [
        ("clean", "transcript", "localview", CLEAN),
        ("stamped", "transcript", "localview", "[0:04:18] sponsors pulley\n[0:04:20] provider"),
        ("other", "transcript", "youtube", "the hearing [7:30] starts"),
    ]
    links = [
        ("whole", "clean", "approves a <mark>dental</mark>\n[0:04:20] <mark>provider</mark> service"),
        ("cut", "clean", "0:04:18] sponsors <mark>pulley</mark>\n[0:04:20 … [0:04:22] agreement between\n[0:04:24"),
        ("untouched", "clean", "approves a <mark>dental</mark> provider"),
        ("not_cleaned_yet", "stamped", "sponsors <mark>pulley</mark>\n[0:04:20] provider"),
        ("other_source", "other", "the <mark>hearing</mark> [7:30] starts"),
    ]
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            cur.executemany("insert into tmp_event_documents values (%s, %s, %s, %s)", docs)
            cur.executemany("insert into tmp_topic_transcript_link values (%s, %s, %s)", links)
            cur.execute(_sync())
            cur.execute("select topic_transcript_link_id, evidence_passage from tmp_topic_transcript_link")
            got = dict(cur.fetchall())
            cur.execute(_sync())
            assert cur.rowcount == 0  # nothing left to do on the next build
    finally:
        conn.close()
    assert got["whole"] == "approves a <mark>dental</mark> <mark>provider</mark> service"
    assert got["cut"] == "sponsors <mark>pulley</mark> … agreement between"
    assert {k: got[k] for k in ("untouched", "not_cleaned_yet", "other_source")} == {
        k: q for k, _, q in links if k in ("untouched", "not_cleaned_yet", "other_source")
    }
    for part in got["whole"].split(" … ") + got["cut"].split(" … "):
        assert part.replace("<mark>", "").replace("</mark>", "") in CLEAN
