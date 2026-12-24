"""Regression tests (#1915): topic_transcript_link casts its aggregated
phraseto_tsquery strings via ::tsquery rather than to_tsquery('english', ...),
so already-stemmed lexemes ('licens', 'picklebal', 'safeti', 'increas') are not
double-stemmed and ts_headline produces highlighted evidence passages."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/topic_transcript_link.sql"


def _render_model() -> str:
    raw = MODEL_SQL.read_text(encoding="utf-8")
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    # The model calls the sensitive-topic screen macros (#1135); dbt loads them globally, so render them first here.
    macros = (REPO_ROOT / "dbt_project/macros/sensitive_topic_evidence.sql").read_text(encoding="utf-8")
    return jinja2.Environment().from_string(macros + "\n" + raw).render(
        ref=lambda name: f"tmp_{name}",
        is_incremental=lambda: False,  # incremental since #2510; render the full path
        var=lambda _name, default=None: default,
        this="tmp_this",
    )


@pytest.mark.db
def test_topic_transcript_link_does_not_double_stem_passages(seeded_db: str) -> None:
    """All six topics reported in #1915 get highlighted <mark> passages; an
    unmatched transcript still yields NULL (never an unhighlighted quote)."""
    sql = _render_model()
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_transcript_place_correction (video_id text, state_code text, state text);
                CREATE TEMP TABLE tmp_civicsearch_topic (
                    topic_id integer,
                    source text,
                    keyword_stats jsonb
                );
                INSERT INTO tmp_civicsearch_topic VALUES
                    (100123, 'curated', '["business license", "business licenses"]'::jsonb),
                    (100006, 'curated', '["pickleball", "pickleball courts"]'::jsonb),
                    (100115, 'curated', '["liquor license", "alcohol sales"]'::jsonb),
                    (100004, 'curated', '["flock safety", "license plate reader"]'::jsonb),
                    (100133, 'curated', '["salary increase", "pay raise"]'::jsonb),
                    (100132, 'curated', '["property tax increase", "tax levy"]'::jsonb);

                CREATE TEMP TABLE tmp_stg_openpublica__transcript (meeting_id text, segments jsonb);

                CREATE TEMP TABLE tmp_int_transcript_keyword_topic (
                    topic_id text,
                    video_id text,
                    state_code text,
                    jurisdiction_name text,
                    n_phrase_hits integer
                );
                INSERT INTO tmp_int_transcript_keyword_topic VALUES
                    ('100123', 'v_biz',   'OH', 'Dayton',     1),
                    ('100006', 'v_pick',  'TX', 'Austin',     1),
                    ('100115', 'v_alc',   'IL', 'Evanston',   1),
                    ('100004', 'v_flock', 'GA', 'Atlanta',    1),
                    ('100133', 'v_sal',   'AL', 'Auburn',     1),
                    ('100132', 'v_tax',   'FL', 'Tampa',      1),
                    ('100006', 'v_none',  'TX', 'Austin',     1);

                CREATE TEMP TABLE tmp_event_documents (
                    video_id text,
                    document_type text,
                    content text,
                    content_length integer,
                    content_tsv tsvector,
                    event_title text,
                    event_date date,
                    state_code text,
                    state text,
                    city text,
                    jurisdiction_name text,
                    video_url text,
                    segments jsonb
                );
                INSERT INTO tmp_event_documents VALUES
                    ('v_biz', 'transcript',
                     'The council discussed renewing the annual business license fee for downtown shops.',
                     82, to_tsvector('english', 'The council discussed renewing the annual business license fee for downtown shops.'),
                     'Council', '2026-04-15', 'OH', 'Ohio', 'Dayton', 'Dayton', 'https://y/v_biz'),
                    ('v_pick', 'transcript',
                     'Neighbors asked the parks board to limit hours at the new pickleball courts.',
                     77, to_tsvector('english', 'Neighbors asked the parks board to limit hours at the new pickleball courts.'),
                     'Parks', '2026-04-16', 'TX', 'Texas', 'Austin', 'Austin', 'https://y/v_pick'),
                    ('v_alc', 'transcript',
                     'Item four is a class C liquor license application for the restaurant on Main.',
                     78, to_tsvector('english', 'Item four is a class C liquor license application for the restaurant on Main.'),
                     'Council', '2026-04-17', 'IL', 'Illinois', 'Evanston', 'Evanston', 'https://y/v_alc'),
                    ('v_flock', 'transcript',
                     'The police chief presented a renewal contract with Flock Safety cameras.',
                     73, to_tsvector('english', 'The police chief presented a renewal contract with Flock Safety cameras.'),
                     'Council', '2026-04-18', 'GA', 'Georgia', 'Atlanta', 'Atlanta', 'https://y/v_flock'),
                    ('v_sal', 'transcript',
                     'Budget committee approved a three percent salary increase for municipal staff.',
                     79, to_tsvector('english', 'Budget committee approved a three percent salary increase for municipal staff.'),
                     'Budget', '2026-04-19', 'AL', 'Alabama', 'Auburn', 'Auburn', 'https://y/v_sal'),
                    ('v_tax', 'transcript',
                     'Residents spoke against the proposed property tax increase for fiscal 2027.',
                     76, to_tsvector('english', 'Residents spoke against the proposed property tax increase for fiscal 2027.'),
                     'Budget', '2026-04-20', 'FL', 'Florida', 'Tampa', 'Tampa', 'https://y/v_tax'),
                    ('v_none', 'transcript',
                     'Minutes of the previous meeting were approved unanimously without comment.',
                     75, to_tsvector('english', 'Minutes of the previous meeting were approved unanimously without comment.'),
                     'Council', '2026-04-21', 'TX', 'Texas', 'Austin', 'Austin', 'https://y/v_none');
                """
            )
            cur.execute(sql)
            passages = {r[2]: r[11] for r in cur.fetchall()}

        for vid in ("v_biz", "v_pick", "v_alc", "v_flock", "v_sal", "v_tax"):
            assert passages[vid] is not None and "<mark>" in passages[vid], f"missing <mark> for {vid}: {passages[vid]!r}"
        assert passages["v_none"] is None
    finally:
        conn.close()
