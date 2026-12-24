"""#5193: a quote that names a speaker's own status only once its caption stamp is gone is not kept."""
from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2

ROOT = Path(__file__).resolve().parents[2] / "dbt_project"
MACROS = "\n".join(
    (ROOT / "macros" / name).read_text(encoding="utf-8")
    for name in ("strip_inline_timestamps.sql", "sensitive_topic_evidence.sql")
)
HOMELESSNESS, DATA_CENTERS = 100018, 1


def _hook(name: str) -> str:
    env = jinja2.Environment()
    env.globals.update(this="tmp_topic_transcript_link", ref=lambda model: f"tmp_{model}")
    return str(getattr(env.from_string(MACROS).module, name)())


def test_a_cleaned_quote_is_screened_again(seeded_db):
    links = [
        ("own_status", HOMELESSNESS, "and i'm\n[0:04:20] <mark>homeless</mark> right now"),
        ("policy_talk", HOMELESSNESS, "forty more beds\n[0:04:20] at the <mark>homeless</mark> shelter"),
        ("other_topic", DATA_CENTERS, "and i'm\n[0:04:20] <mark>homeless</mark> right now"),
        ("no_quote", HOMELESSNESS, None),
    ]
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute("create temp table tmp_event_documents (video_id text, document_type text, document_source text, content text)")
            cur.execute("create temp table tmp_topic_transcript_link (id text primary key, topic_id int, video_id text, evidence_passage text)")
            cur.execute("insert into tmp_event_documents values ('v', 'transcript', 'localview', 'cleaned words')")
            cur.executemany("insert into tmp_topic_transcript_link values (%s, %s, 'v', %s)", links)
            cur.execute(_hook("topic_quote_screen_sync"))
            assert cur.rowcount == 0  # the stamp hides the phrase from the screen: this is how it was saved
            cur.execute(_hook("topic_quote_stamp_sync"))
            cur.execute(_hook("topic_quote_screen_sync"))
            cur.execute("select id, evidence_passage from tmp_topic_transcript_link")
            got = dict(cur.fetchall())
            cur.execute(_hook("topic_quote_screen_sync"))
            assert cur.rowcount == 0
    finally:
        conn.close()
    assert got == {
        "own_status": None,
        "policy_talk": "forty more beds at the <mark>homeless</mark> shelter",
        "other_topic": "and i'm <mark>homeless</mark> right now",
        "no_quote": None,
    }


def test_the_screen_is_the_last_step_of_the_model():
    sql = (ROOT / "models/marts/topic_transcript_link.sql").read_text(encoding="utf-8")
    hooks = next(line for line in sql.splitlines() if "post_hook" in line)
    assert hooks.index("topic_link_sync") < hooks.index("topic_quote_stamp_sync") < hooks.index("topic_quote_screen_sync")
