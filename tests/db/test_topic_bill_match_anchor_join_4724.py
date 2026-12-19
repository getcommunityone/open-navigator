"""#4724: anchor-token hash join in int_topic_bill_match matches legacy all_regex identically.

Uses a disposable database ending in ``_test`` inside the throwaway ``seeded_db``
Postgres cluster (``tests/db/conftest.py``), never touching any live warehouse database.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import psycopg2
import pytest

from tests.test_failure_grid_800 import is_disposable_dsn

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MODEL_SQL = (_REPO_ROOT / "dbt_project/models/intermediate/int_topic_bill_match.sql").read_text(encoding="utf-8")


@pytest.fixture
def anchor_conn(seeded_db: str) -> Iterator[object]:
    db_name = "topic_bill_match_anchor_4724_test"
    test_dsn = seeded_db.replace("/postgres?", f"/{db_name}?")
    assert is_disposable_dsn(test_dsn)

    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
            cur.execute(f"CREATE DATABASE {db_name}")

        conn = psycopg2.connect(test_dsn)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE curated_topics (
                        topic_id integer PRIMARY KEY,
                        query_id text NOT NULL,
                        keywords text NOT NULL
                    );
                    CREATE TABLE topic_legislation_scope (
                        topic_query_id text PRIMARY KEY,
                        drop_keywords text,
                        require_pattern text,
                        exclude_pattern text
                    );
                    CREATE TABLE bills (
                        bill_uid text PRIMARY KEY,
                        txt text NOT NULL
                    );
                    """
                )
            conn.commit()
            yield conn
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        admin.close()


def test_model_uses_anchor_join_and_materialized_ctes() -> None:
    assert "anchors as materialized" in _MODEL_SQL
    assert "no_anchor_topics as materialized" in _MODEL_SQL
    assert "new_bill_text as materialized" in _MODEL_SQL
    assert "changed_bill_text as materialized" in _MODEL_SQL
    assert "all_regex as" not in _MODEL_SQL
    assert "enable_mergejoin = off" in _MODEL_SQL
    assert "strpos(bt.txt, a.keyword) > 0" in _MODEL_SQL


@pytest.mark.db
def test_anchor_join_matches_legacy_regex_edge_cases(anchor_conn) -> None:
    with anchor_conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO curated_topics (topic_id, query_id, keywords) VALUES (%s, %s, %s)",
            [
                (1, "data-centers", "data center|hyperscale"),
                (2, "short-term-rentals", "short-term rental|airbnb"),
                (3, "immigration", "287(g)|sanctuary"),
                (4, "env", "environmental protection act"),
                (5, "punct-only", "---"),
                (6, "accented", "café"),
            ],
        )
        cur.executemany(
            "INSERT INTO bills (bill_uid, txt) VALUES (%s, %s)",
            [
                ("plural-s", "tax rules for data centers in 2026"),
                ("plural-es", "new sanctuaryes zoning test"),
                ("hyphen-plural", "ban on short-term rentals near beaches"),
                ("boundary-miss", "xshort-term rental and foo_data center_bar"),
                ("parens-kw", "county section 287(g) agreements"),
                ("non-last-longest", "amending the environmental protection act of 2026"),
                ("non-last-plural-miss", "environmentals protection act"),
                ("non-alnum-kw", "placeholder --- clause"),
                ("accented-hit", "municipal café licensing"),
                ("no-hit", "general highway maintenance appropriation"),
            ],
        )
        cur.execute(
            """
            WITH topics AS MATERIALIZED (
                SELECT
                    t.topic_id::integer AS topic_id,
                    lower(trim(k)) AS keyword,
                    regexp_replace(lower(trim(k)), '([.^$*+?()\\[\\]{}|\\\\-])', '\\\\\\1', 'g') AS kw_re
                FROM curated_topics t
                CROSS JOIN LATERAL regexp_split_to_table(t.keywords, '\\|') k
                WHERE trim(k) <> ''
            ),
            escaped AS MATERIALIZED (
                SELECT
                    topic_id,
                    keyword,
                    kw_re,
                    (
                        SELECT array_agg(tok)
                        FROM unnest(regexp_split_to_array(keyword, '[^a-z0-9]+')) tok
                        WHERE tok <> ''
                    ) AS toks
                FROM topics
            ),
            anchors AS MATERIALIZED (
                SELECT DISTINCT
                    e.topic_id,
                    e.keyword,
                    '\\m' || e.kw_re || '(s|es)?\\M' AS kw_rx,
                    v.tok_variant AS anchor
                FROM escaped e
                CROSS JOIN LATERAL (
                    SELECT
                        t,
                        ord,
                        (ord = array_length(e.toks, 1)) AS is_last,
                        row_number() OVER (ORDER BY length(t) DESC, ord DESC) AS rn
                    FROM unnest(e.toks) WITH ORDINALITY AS u(t, ord)
                ) pick
                CROSS JOIN LATERAL (
                    SELECT pick.t AS tok_variant
                    UNION ALL SELECT pick.t || 's' WHERE pick.is_last
                    UNION ALL SELECT pick.t || 'es' WHERE pick.is_last
                ) v
                WHERE array_length(e.toks, 1) IS NOT NULL
                  AND pick.rn = 1
            ),
            no_anchor_topics AS MATERIALIZED (
                SELECT
                    e.topic_id,
                    '\\m(' || string_agg(e.kw_re, '|' ORDER BY length(e.kw_re) DESC, e.kw_re) || ')(s|es)?\\M' AS rx
                FROM escaped e
                WHERE array_length(e.toks, 1) IS NULL
                GROUP BY e.topic_id
            ),
            topic_regex AS MATERIALIZED (
                SELECT
                    topic_id,
                    '\\m(' || string_agg(kw_re, '|' ORDER BY length(kw_re) DESC, kw_re) || ')(s|es)?\\M' AS rx
                FROM escaped
                GROUP BY topic_id
            ),
            legacy AS (
                SELECT b.bill_uid, tr.topic_id, (regexp_match(b.txt, tr.rx))[1] AS matched_term
                FROM bills b
                JOIN topic_regex tr ON b.txt ~ tr.rx
            ),
            anchor_hits AS (
                SELECT b.bill_uid, a.topic_id
                FROM bills b
                CROSS JOIN LATERAL unnest(regexp_split_to_array(b.txt, '[^a-z0-9]+')) AS tok
                JOIN anchors a ON a.anchor = tok
                WHERE strpos(b.txt, a.keyword) > 0
                  AND b.txt ~ a.kw_rx
                UNION
                SELECT b.bill_uid, na.topic_id
                FROM bills b
                JOIN no_anchor_topics na ON b.txt ~ na.rx
            ),
            modern AS (
                SELECT b.bill_uid, tr.topic_id, (regexp_match(b.txt, tr.rx))[1] AS matched_term
                FROM anchor_hits h
                JOIN bills b ON b.bill_uid = h.bill_uid
                JOIN topic_regex tr ON tr.topic_id = h.topic_id
            )
            SELECT
                (SELECT count(*) FROM (SELECT * FROM legacy EXCEPT SELECT * FROM modern) d1) AS only_legacy,
                (SELECT count(*) FROM (SELECT * FROM modern EXCEPT SELECT * FROM legacy) d2) AS only_modern,
                (SELECT count(*) FROM legacy) AS legacy_count,
                (SELECT count(*) FROM modern) AS matched_count
            """
        )
        only_legacy, only_modern, legacy_count, matched_count = cur.fetchone()
    assert only_legacy == 0
    assert only_modern == 0
    assert matched_count == legacy_count
    assert matched_count >= 4
