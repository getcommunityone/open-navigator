"""#1974: event_document_id stays stable across builds (hash of video_id, not ROW_NUMBER)."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/event_documents.sql"

LONG = "the council discussed the budget and voted on the ordinance " * 3


def _full_build_sql() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"^-- depends_on:.*\n", "", raw, flags=re.M)
    raw = re.sub(r"\{#.*?#\}", "", raw, flags=re.S)
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.S)
    return jinja2.Environment().from_string(raw).render(
        is_incremental=lambda: False,
        var=lambda _name, default=None: default,
        target=type("T", (), {"name": "dev"})(),
        ref=lambda name: f"tmp_{name}",
        source=lambda _schema, name: f"tmp_{name}",
        this="tmp_event_documents",
    )


SETUP = f"""
CREATE TEMP TABLE tmp_int_event_documents__source (
    event_id bigint, video_id text, raw_text text, segments jsonb, language text,
    is_auto_generated boolean, transcript_source text, created_at timestamp,
    event_title text, event_date date, jurisdiction_name text, jurisdiction_type text,
    state_code text, state text, city text, video_url text
);
INSERT INTO tmp_int_event_documents__source VALUES
    (1, 'FmMdDqbWyQs', '{LONG}', NULL, 'en', true, 'youtube', '2026-01-01',
     'Albany', '2026-11-18', 'Albany', 'city', 'OR', 'Oregon', 'Albany', 'https://youtu.be/FmMdDqbWyQs'),
    (2, 'yIaUCus30rQ', '{LONG}', NULL, 'en', true, 'localview', '2026-01-01',
     'Alva', '2021-11-15', 'Alva', 'city', 'OK', 'Oklahoma', 'Alva', NULL);
CREATE TEMP TABLE tmp_int_event_documents__meta AS
SELECT video_id, event_id, transcript_source, created_at, event_title, event_date,
       jurisdiction_name, jurisdiction_type, state_code, state, city, video_url
FROM tmp_int_event_documents__source;
CREATE TEMP TABLE tmp_stg_openpublica__transcript (meeting_id text, segment_count int);
CREATE TEMP TABLE tmp_events_text_search (video_id text, segments jsonb);
"""


@pytest.mark.db
def test_event_document_id_is_a_hash_of_video_id_not_row_number(seeded_db: str) -> None:
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(SETUP)
            sql = _full_build_sql()
            # The SELECT must hash video_id; comments may still mention the old ROW_NUMBER path.
            assert re.search(
                r"as\s+event_document_id",
                sql,
                flags=re.I,
            )
            id_expr = re.search(
                r"([^\n]+)\s+as\s+event_document_id",
                sql,
                flags=re.I,
            )
            assert id_expr and "md5(video_id)" in id_expr.group(1).lower()
            assert "row_number()" not in id_expr.group(1).lower()
            cur.execute(f"CREATE TEMP TABLE build1 AS {sql}")
            cur.execute(f"CREATE TEMP TABLE build2 AS {sql}")
            cur.execute(
                """
                SELECT b1.video_id, b1.event_document_id, b2.event_document_id,
                       ('x' || substr(md5(b1.video_id), 1, 15))::bit(60)::bigint AS expected
                FROM build1 b1 JOIN build2 b2 USING (video_id)
                ORDER BY b1.video_id
                """
            )
            rows = cur.fetchall()
            assert len(rows) == 2
            for video_id, id1, id2, expected in rows:
                assert id1 == id2 == expected, video_id
    finally:
        conn.close()
