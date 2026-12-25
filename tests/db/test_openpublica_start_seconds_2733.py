"""#2733: Open Publica topic links start at the caption where the topic is first said."""

from __future__ import annotations

import json
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
CAPTIONS = [
    {"start": 0.5, "text": "Good evening. The datacentral office is closed."},
    {"start": 12.25, "text": "Next is the data"},
    {"start": 15, "text": "center on Route 9, and then pickleball."},
    {"start": 40, "text": "More on the data center."},
]


def _env() -> jinja2.Environment:
    return jinja2.Environment(extensions=["jinja2.ext.do"])


def _rows_sql(video_sql: str) -> str:
    macro = (DBT / "macros/recut_openpublica_start_seconds.sql").read_text(encoding="utf-8")
    macro = macro.split("{% macro recut_openpublica_start_seconds", 1)[0]
    template = macro + "{{ openpublica_start_second_rows(video_sql) }}"
    return _env().from_string(template, globals={"ref": lambda n: f"tmp_{n}"}).render(video_sql=video_sql)


def _model_sql() -> str:
    raw = (DBT / "models/marts/topic_transcript_link.sql").read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    screen = (DBT / "macros/sensitive_topic_evidence.sql").read_text(encoding="utf-8")
    return _env().from_string(screen + "\n" + raw).render(
        ref=lambda n: f"tmp_{n}", is_incremental=lambda: False, var=lambda _n, default=None: default, this="tmp_this"
    )


@pytest.fixture()
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as c:
            c.execute(
                """
                create temp table tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                create temp table tmp_civicsearch_topic (topic_id integer, source text, keyword_stats jsonb);
                insert into tmp_civicsearch_topic values
                    (1, 'curated', '["data center"]'), (2, 'curated', '["pickleball"]'), (3, 'curated', '["trestle"]');
                create temp table tmp_stg_openpublica__transcript (meeting_id text, segments jsonb);
                """
            )
            c.execute("insert into tmp_stg_openpublica__transcript values ('m1', %s)", (json.dumps(CAPTIONS),))
            yield c
    finally:
        conn.close()


@pytest.mark.db
def test_start_is_the_caption_where_the_first_keyword_begins(cur) -> None:
    cur.execute(
        """
        create temp table tmp_topic_transcript_link
            (topic_transcript_link_id text, topic_id integer, video_id text, start_seconds numeric);
        insert into tmp_topic_transcript_link values
            ('split', 1, 'openpublica:m1', null), ('single', 2, 'openpublica:m1', null),
            ('unsaid', 3, 'openpublica:m1', null), ('timed', 2, 'openpublica:m1', 99),
            ('no_transcript', 1, 'openpublica:m2', null), ('youtube', 1, 'abc', null)
        """
    )
    cur.execute(_rows_sql("select video_id from tmp_topic_transcript_link"))
    # The phrase split over two captions starts at the first; "datacentral" is not the topic; "unsaid" stays empty.
    assert {k: float(v) for k, v in cur.fetchall()} == {"split": 12.25, "single": 15.0}


@pytest.mark.db
def test_a_recut_link_keeps_its_start_when_the_document_has_no_segments(cur) -> None:
    text = " ".join(c["text"] for c in CAPTIONS)
    cur.execute(
        """
        create temp table tmp_int_transcript_keyword_topic
            (topic_id text, video_id text, state_code text, jurisdiction_name text, n_phrase_hits integer);
        insert into tmp_int_transcript_keyword_topic values
            ('2', 'openpublica:m1', 'AL', 'Testville', 1), ('2', 'localview1', 'AL', 'Testville', 1);
        create temp table tmp_event_documents (video_id text, document_type text, content text, content_length integer,
            content_tsv tsvector, event_title text, event_date date, state_code text, state text, city text,
            jurisdiction_name text, video_url text, segments jsonb);
        """
    )
    for video in ("openpublica:m1", "localview1"):
        cur.execute(
            "insert into tmp_event_documents (video_id, document_type, content, content_length, content_tsv) "
            "values (%s, 'transcript', %s, 1, to_tsvector('english', %s))",
            (video, text, text),
        )
    cur.execute(_model_sql())
    cols = [c.name for c in cur.description]
    rows = {r["video_id"]: r["start_seconds"] for r in (dict(zip(cols, r)) for r in cur.fetchall())}
    assert float(rows["openpublica:m1"]) == 15.0
    assert rows["localview1"] is None
