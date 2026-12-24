"""#1135: on sensitive topics, an evidence passage in which a speaker talks about their own status (housing,
immigration, health or addiction, being a victim) is not served; the tile then shows no quote.

Renders topic_transcript_link with the macros it calls and runs it on the throwaway Postgres against synthetic
transcripts. The same passage on a topic that is not sensitive is still served, and a passage about policy (not the
speaker's own status) on a sensitive topic is still served.
"""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/topic_transcript_link.sql"
MACROS_SQL = REPO_ROOT / "dbt_project/macros/sensitive_topic_evidence.sql"

pytestmark = pytest.mark.db

HOMELESS, IMMIGRATION, DRUGS, DV, PICKLEBALL = 100018, 100019, 100009, 100013, 100006


def _render() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    macros = MACROS_SQL.read_text(encoding="utf-8")
    return jinja2.Environment().from_string(macros + "\n" + raw).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: False,  # incremental since #2510; render the full path
        var=lambda _name, default=None: default,
        this="tmp_this",
    )


# (video_id, topic_id, keyword, transcript)
DOCS = [
    ("v_home_self", HOMELESS, "homeless",
     "Public comment. Speaker three: I am homeless right now and I sleep near the library, and the homeless shelter is full."),
    ("v_home_policy", HOMELESS, "homeless",
     "The council voted to fund forty more beds at the homeless shelter on Fifth Street next winter."),
    ("v_imm_self", IMMIGRATION, "sanctuary city",
     "I'm undocumented and I have lived here twelve years, please keep this a sanctuary city for families like mine."),
    ("v_imm_policy", IMMIGRATION, "sanctuary city",
     "The resolution would declare the town a sanctuary city and limit cooperation with federal agents."),
    ("v_drug_self", DRUGS, "fentanyl",
     "I'm in recovery from fentanyl addiction, two years clean, and the treatment program saved my life."),
    ("v_dv_self", DV, "domestic violence",
     "My husband beat me for years and the domestic violence shelter was the only place that took us in."),
    ("v_pickle_self", PICKLEBALL, "pickleball",
     "I am homeless some weekends because I live at the pickleball courts, ha ha, the new courts are that good."),
]


@pytest.fixture()
def passages(seeded_db):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);"
                "CREATE TEMP TABLE tmp_civicsearch_topic (topic_id integer, source text, keyword_stats jsonb);"
                "CREATE TEMP TABLE tmp_stg_openpublica__transcript (meeting_id text, segments jsonb);"
                "CREATE TEMP TABLE tmp_int_transcript_keyword_topic (topic_id text, video_id text, state_code text, "
                "jurisdiction_name text, n_phrase_hits integer);"
                "CREATE TEMP TABLE tmp_event_documents (video_id text, document_type text, content text, "
                "content_length integer, content_tsv tsvector, event_title text, event_date date, state_code text, "
                "state text, city text, jurisdiction_name text, video_url text, segments jsonb);"
            )
            topics = {(t, kw) for _, t, kw, _ in DOCS}
            for t, kw in topics:
                cur.execute("INSERT INTO tmp_civicsearch_topic VALUES (%s, 'curated', %s::jsonb)", (t, f'["{kw}"]'))
            for vid, t, _kw, text in DOCS:
                cur.execute(
                    "INSERT INTO tmp_int_transcript_keyword_topic VALUES (%s, %s, 'AL', 'Testville', 1)", (str(t), vid)
                )
                cur.execute(
                    "INSERT INTO tmp_event_documents VALUES (%s, 'transcript', %s, %s, to_tsvector('english', %s), "
                    "'Council', '2026-04-15', 'AL', 'Alabama', 'Testville', 'Testville', %s)",
                    (vid, text, len(text), text, f"https://y/{vid}"),
                )
            cur.execute(_render())
            cols = [c.name for c in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()
    return {r["video_id"]: r["evidence_passage"] for r in rows}


def test_first_person_status_passages_on_sensitive_topics_are_not_served(passages):
    for vid in ("v_home_self", "v_imm_self", "v_drug_self", "v_dv_self"):
        assert passages[vid] is None, f"{vid} was served: {passages[vid]!r}"


def test_policy_passages_on_sensitive_topics_are_still_served(passages):
    for vid in ("v_home_policy", "v_imm_policy"):
        assert passages[vid] is not None and "<mark>" in passages[vid], vid


def test_topics_that_are_not_sensitive_are_not_screened(passages):
    assert passages["v_pickle_self"] is not None and "<mark>" in passages["v_pickle_self"]
