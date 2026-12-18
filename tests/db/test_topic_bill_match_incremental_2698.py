"""#2698: incremental int_topic_bill_match stays equal to a full rebuild across all 4 scenarios.

Uses a disposable database ending in ``_test`` inside the throwaway ``seeded_db``
Postgres cluster (``tests/db/conftest.py``), never touching any live warehouse database.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import psycopg2
import pytest

from tests.test_failure_grid_800 import is_disposable_dsn

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MODEL_SQL = (_REPO_ROOT / "dbt_project/models/intermediate/int_topic_bill_match.sql").read_text(encoding="utf-8")
_HASH_SQL = (_REPO_ROOT / "dbt_project/models/intermediate/int_topic_bill_match_hash.sql").read_text(encoding="utf-8")
_SYNC_SQL = (_REPO_ROOT / "dbt_project/macros/topic_bill_match_sync.sql").read_text(encoding="utf-8")


@pytest.fixture
def bill_match_conn(seeded_db: str) -> Iterator[object]:
    db_name = "topic_bill_match_2698_test"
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
                    CREATE SCHEMA IF NOT EXISTS intermediate;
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
                        ocd_bill_id text NOT NULL,
                        identifier text,
                        title text,
                        subject jsonb,
                        state_code text,
                        dbt_loaded_at timestamptz NOT NULL
                    );
                    CREATE TABLE stg_openstates__bill_abstract (
                        ocd_bill_id text PRIMARY KEY,
                        abstract_text text
                    );
                    CREATE VIEW int_topic_bill_match_hash AS
                    SELECT
                        t.topic_id::integer AS topic_id,
                        t.query_id::text AS topic_query_id,
                        md5(
                            jsonb_build_array(
                                t.topic_id,
                                coalesce(t.query_id, ''),
                                coalesce(t.keywords, ''),
                                coalesce(sc.drop_keywords, ''),
                                coalesce(sc.require_pattern, ''),
                                coalesce(sc.exclude_pattern, ''),
                                coalesce(g.exclude_pattern, '')
                            )::text
                        )::text AS topic_match_hash
                    FROM curated_topics t
                    LEFT JOIN topic_legislation_scope sc ON sc.topic_query_id = t.query_id
                    LEFT JOIN topic_legislation_scope g ON g.topic_query_id = '*';

                    CREATE TABLE intermediate.int_topic_bill_match_scan (
                        topic_id integer PRIMARY KEY,
                        topic_match_hash text NOT NULL,
                        scanned_at timestamptz NOT NULL
                    );
                    CREATE TABLE intermediate.int_topic_bill_match (
                        topic_id integer NOT NULL,
                        topic_query_id text NOT NULL,
                        bill_uid text NOT NULL,
                        matched_term text NOT NULL,
                        topic_match_hash text NOT NULL,
                        bill_updated_at timestamp NOT NULL,
                        _scanned_at timestamptz NOT NULL,
                        PRIMARY KEY (topic_id, bill_uid)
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


def _run_incremental(conn, *, full_scan: bool, run_started_at: str) -> None:
    """Execute the exact int_topic_bill_match + topic_bill_match_sync logic in disposable Postgres."""
    with conn.cursor() as cur:
        if full_scan:
            scanned_through = datetime(1900, 1, 1)
        else:
            cur.execute("SELECT coalesce(max(bill_updated_at), '1900-01-01'::timestamp) FROM intermediate.int_topic_bill_match")
            scanned_through = cur.fetchone()[0]

        base_ctes = """
            WITH hashes AS (
                SELECT topic_id, topic_query_id, topic_match_hash FROM int_topic_bill_match_hash
            ),
            topics AS (
                SELECT t.topic_id::integer AS topic_id, t.query_id::text AS topic_query_id, lower(trim(k)) AS keyword
                FROM curated_topics t
                CROSS JOIN LATERAL regexp_split_to_table(t.keywords, '\\|') k
                LEFT JOIN topic_legislation_scope sc ON sc.topic_query_id = t.query_id
                WHERE trim(k) <> ''
                  AND lower(trim(k)) NOT IN (
                      SELECT lower(trim(d)) FROM regexp_split_to_table(coalesce(sc.drop_keywords, ''), '\\|') d
                  )
            ),
            escaped AS (
                SELECT topic_id, topic_query_id, keyword,
                       regexp_replace(keyword, '([.^$*+?()\\[\\]{}|\\\\-])', '\\\\\\1', 'g') AS kw_re
                FROM topics
            ),
            topic_regex AS (
                SELECT e.topic_id, e.topic_query_id, h.topic_match_hash,
                       '\\m(' || string_agg(e.kw_re, '|' ORDER BY length(e.kw_re) DESC, e.kw_re) || ')(s|es)?\\M' AS rx
                FROM escaped e
                JOIN hashes h ON h.topic_id = e.topic_id
                GROUP BY e.topic_id, e.topic_query_id, h.topic_match_hash
            ),
            all_regex AS (
                SELECT '\\m(' || string_agg(DISTINCT kw_re, '|') || ')(s|es)?\\M' AS rx FROM escaped
            ),
            bill_text AS (
                SELECT
                    b.bill_uid,
                    (b.dbt_loaded_at AT TIME ZONE 'UTC') AS bill_updated_at,
                    lower(coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')) AS cat_txt,
                    lower(
                        coalesce((
                            SELECT string_agg(sj, ' ')
                            FROM jsonb_array_elements_text(
                                CASE WHEN jsonb_typeof(b.subject) = 'array' THEN b.subject ELSE '[]'::jsonb END
                            ) sj
                        ), '') || ' ' || coalesce(b.title, '') || ' ' || coalesce(a.abstract_text, '')
                    ) AS txt
                FROM bills b
                LEFT JOIN stg_openstates__bill_abstract a ON a.ocd_bill_id = b.ocd_bill_id
                WHERE b.state_code IS NOT NULL AND coalesce(b.identifier, '') !~ '^GM '
            ),
        """
        if full_scan:
            legs = """
                candidates AS (
                    SELECT bt.* FROM bill_text bt WHERE bt.txt ~ (SELECT rx FROM all_regex)
                ),
                matched AS (
                    SELECT tr.topic_id, tr.topic_query_id, c.bill_uid,
                           (regexp_match(c.txt, tr.rx))[1] AS matched_term,
                           tr.topic_match_hash, c.bill_updated_at, c.txt, c.cat_txt
                    FROM candidates c JOIN topic_regex tr ON c.txt ~ tr.rx
                ),
            """
            params = {"run_ts": run_started_at}
        else:
            legs = """
                changed_topic_ids AS (
                    SELECT h.topic_id FROM int_topic_bill_match_hash h
                    WHERE NOT EXISTS (
                        SELECT 1 FROM intermediate.int_topic_bill_match_scan l
                        WHERE l.topic_id = h.topic_id AND l.topic_match_hash = h.topic_match_hash
                    )
                      AND NOT EXISTS (
                        SELECT 1 FROM intermediate.int_topic_bill_match t
                        WHERE t.topic_id = h.topic_id AND t.topic_match_hash = h.topic_match_hash
                    )
                ),
                changed_topic_regex AS (
                    SELECT tr.* FROM topic_regex tr JOIN changed_topic_ids ct ON ct.topic_id = tr.topic_id
                ),
                changed_all_regex AS (
                    SELECT '\\m(' || string_agg(DISTINCT e.kw_re, '|') || ')(s|es)?\\M' AS rx
                    FROM escaped e JOIN changed_topic_ids ct ON ct.topic_id = e.topic_id
                ),
                new_bills AS (
                    SELECT bt.* FROM bill_text bt
                    WHERE bt.bill_updated_at > %(hw)s AND bt.txt ~ (SELECT rx FROM all_regex)
                ),
                leg_new_bills AS (
                    SELECT tr.topic_id, tr.topic_query_id, c.bill_uid,
                           (regexp_match(c.txt, tr.rx))[1] AS matched_term,
                           tr.topic_match_hash, c.bill_updated_at, c.txt, c.cat_txt
                    FROM new_bills c JOIN topic_regex tr ON c.txt ~ tr.rx
                ),
                changed_candidates AS (
                    SELECT bt.* FROM bill_text bt
                    WHERE EXISTS (SELECT 1 FROM changed_topic_ids)
                      AND bt.bill_updated_at <= %(hw)s
                      AND bt.txt ~ (SELECT rx FROM changed_all_regex)
                ),
                leg_changed_topics AS (
                    SELECT tr.topic_id, tr.topic_query_id, c.bill_uid,
                           (regexp_match(c.txt, tr.rx))[1] AS matched_term,
                           tr.topic_match_hash, c.bill_updated_at, c.txt, c.cat_txt
                    FROM changed_candidates c JOIN changed_topic_regex tr ON c.txt ~ tr.rx
                ),
                matched AS (
                    SELECT * FROM leg_new_bills UNION ALL SELECT * FROM leg_changed_topics
                ),
            """
            params = {"hw": scanned_through, "run_ts": run_started_at}

        upsert_sql = (
            base_ctes
            + legs
            + """
                scoped AS (
                    SELECT m.topic_id::integer, m.topic_query_id::text, m.bill_uid::text,
                           m.matched_term::text, m.topic_match_hash::text,
                           m.bill_updated_at::timestamp, %(run_ts)s::timestamptz AS _scanned_at
                    FROM matched m
                    LEFT JOIN topic_legislation_scope s ON s.topic_query_id = m.topic_query_id
                    LEFT JOIN topic_legislation_scope g ON g.topic_query_id = '*'
                    WHERE (nullif(s.require_pattern, '') IS NULL OR m.txt ~ s.require_pattern)
                      AND (nullif(s.exclude_pattern, '') IS NULL OR m.cat_txt !~ s.exclude_pattern)
                      AND (nullif(g.exclude_pattern, '') IS NULL OR m.cat_txt !~ g.exclude_pattern)
                )
                INSERT INTO intermediate.int_topic_bill_match
                    (topic_id, topic_query_id, bill_uid, matched_term, topic_match_hash, bill_updated_at, _scanned_at)
                SELECT * FROM scoped
                ON CONFLICT (topic_id, bill_uid) DO UPDATE SET
                    topic_query_id = excluded.topic_query_id,
                    matched_term = excluded.matched_term,
                    topic_match_hash = excluded.topic_match_hash,
                    bill_updated_at = excluded.bill_updated_at,
                    _scanned_at = excluded._scanned_at
            """
        )
        cur.execute(upsert_sql, params)

        # Post-hook sync
        cur.execute(
            """
            DELETE FROM intermediate.int_topic_bill_match t
            WHERE NOT EXISTS (
                SELECT 1 FROM bills b
                WHERE b.bill_uid = t.bill_uid AND b.state_code IS NOT NULL AND coalesce(b.identifier, '') !~ '^GM '
            );
            DELETE FROM intermediate.int_topic_bill_match t
            WHERE NOT EXISTS (
                SELECT 1 FROM int_topic_bill_match_hash h
                WHERE h.topic_id = t.topic_id AND h.topic_match_hash = t.topic_match_hash
            );
            DELETE FROM intermediate.int_topic_bill_match t
            USING bills b
            WHERE b.bill_uid = t.bill_uid
              AND (b.dbt_loaded_at AT TIME ZONE 'UTC') > t.bill_updated_at
              AND t._scanned_at IS DISTINCT FROM %(run_ts)s::timestamptz;
            DELETE FROM intermediate.int_topic_bill_match_scan s
            WHERE NOT EXISTS (
                SELECT 1 FROM int_topic_bill_match_hash h WHERE h.topic_id = s.topic_id
            );
            INSERT INTO intermediate.int_topic_bill_match_scan (topic_id, topic_match_hash, scanned_at)
            SELECT h.topic_id, h.topic_match_hash, %(run_ts)s::timestamptz FROM int_topic_bill_match_hash h
            ON CONFLICT (topic_id) DO UPDATE
            SET topic_match_hash = excluded.topic_match_hash, scanned_at = excluded.scanned_at
            WHERE intermediate.int_topic_bill_match_scan.topic_match_hash IS DISTINCT FROM excluded.topic_match_hash;
            """,
            {"run_ts": run_started_at},
        )
        if full_scan:
            cur.execute(
                "DELETE FROM intermediate.int_topic_bill_match WHERE _scanned_at IS DISTINCT FROM %(run_ts)s::timestamptz",
                {"run_ts": run_started_at},
            )
    conn.commit()


def test_model_and_macro_declare_contract_columns_and_sync_hooks() -> None:
    assert "unique_key=['topic_id', 'bill_uid']" in _MODEL_SQL
    assert "topic_bill_match_scan_table()" in _MODEL_SQL
    assert "topic_bill_match_sync()" in _MODEL_SQL
    assert "int_topic_bill_match_hash" in _MODEL_SQL
    assert "at time zone 'UTC'" in _MODEL_SQL
    assert "is distinct from '{{ run_started_at }}'::timestamptz" in _SYNC_SQL
    assert "at time zone 'UTC'" in _SYNC_SQL
    assert "topic_match_hash" in _HASH_SQL
    assert "jsonb_build_array" in _HASH_SQL
    assert "t.query_id" in _HASH_SQL


@pytest.mark.db
def test_incremental_matches_full_rebuild_across_all_scenarios(bill_match_conn) -> None:
    with bill_match_conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO curated_topics (topic_id, query_id, keywords) VALUES (%s, %s, %s)",
            [
                (100018, "data-centers", "data center|hyperscale"),
                (100003, "short-term-rentals", "short-term rental|airbnb"),
            ],
        )
        cur.executemany(
            "INSERT INTO bills (bill_uid, ocd_bill_id, identifier, title, subject, state_code, dbt_loaded_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [
                ("b1", "ocd-1", "HB 1", "Data center tax credit", "[]", "AL", "2026-12-01T00:00:00Z"),
                ("b2", "ocd-2", "HB 2", "Short-term rental permits", "[]", "AL", "2026-12-01T00:00:00Z"),
                ("b3", "ocd-3", "HB 3", "Highway maintenance", "[]", "AL", "2026-12-01T00:00:00Z"),
            ],
        )
    bill_match_conn.commit()

    # 1. Initial full scan
    _run_incremental(bill_match_conn, full_scan=True, run_started_at="2026-12-02T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id, bill_uid, matched_term FROM intermediate.int_topic_bill_match ORDER BY 1, 2")
        assert cur.fetchall() == [(100003, "b2", "short-term rental"), (100018, "b1", "data center")]

    # 2. Incremental: new bill added + existing bill b1 updated so it no longer mentions data centers
    with bill_match_conn.cursor() as cur:
        cur.execute(
            "INSERT INTO bills VALUES ('b4', 'ocd-4', 'HB 4', 'Hyperscale facility siting', '[]', 'AL', '2026-12-03T00:00:00Z')"
        )
        cur.execute(
            "UPDATE bills SET title = 'General tax credit', dbt_loaded_at = '2026-12-03T00:00:00Z' WHERE bill_uid = 'b1'"
        )
    bill_match_conn.commit()
    _run_incremental(bill_match_conn, full_scan=False, run_started_at="2026-12-04T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id, bill_uid, matched_term FROM intermediate.int_topic_bill_match ORDER BY 1, 2")
        assert cur.fetchall() == [(100003, "b2", "short-term rental"), (100018, "b4", "hyperscale")]

    # 3. Incremental: topic keyword hash changes for 100003 (adds 'highway') -> rescans older bill b3
    with bill_match_conn.cursor() as cur:
        cur.execute(
            "UPDATE curated_topics SET keywords = 'short-term rental|airbnb|highway' WHERE topic_id = 100003"
        )
    bill_match_conn.commit()
    _run_incremental(bill_match_conn, full_scan=False, run_started_at="2026-12-05T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id, bill_uid, matched_term FROM intermediate.int_topic_bill_match ORDER BY 1, 2")
        inc_rows = cur.fetchall()
        assert inc_rows == [
            (100003, "b2", "short-term rental"),
            (100003, "b3", "highway"),
            (100018, "b4", "hyperscale"),
        ]

    # 4. Full rebuild produces exact same rows (0 EXCEPT diff)
    _run_incremental(bill_match_conn, full_scan=True, run_started_at="2026-12-06T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id, bill_uid, matched_term FROM intermediate.int_topic_bill_match ORDER BY 1, 2")
        assert cur.fetchall() == inc_rows

    # 5. Deleted bill, ^GM nomination, zero-match topic, scope rules, query_id rename, and topic removal
    with bill_match_conn.cursor() as cur:
        cur.execute("DELETE FROM bills WHERE bill_uid = 'b4'")
        cur.execute(
            "INSERT INTO bills VALUES ('b5', 'ocd-5', 'GM 12', 'Short-term rental nominee', '[]', 'HI', '2026-12-07T00:00:00Z')"
        )
        cur.execute(
            "INSERT INTO curated_topics (topic_id, query_id, keywords) VALUES (100099, 'zero-match', 'quantum zebra')"
        )
        cur.execute(
            "INSERT INTO topic_legislation_scope VALUES ('str-renamed', 'highway', NULL, 'nominee')"
        )
        cur.execute(
            "INSERT INTO stg_openstates__bill_abstract VALUES ('ocd-2', 'Annual renewal of airbnb permits')"
        )
        cur.execute(
            "UPDATE curated_topics SET query_id = 'str-renamed' WHERE topic_id = 100003"
        )
    bill_match_conn.commit()
    _run_incremental(bill_match_conn, full_scan=False, run_started_at="2026-12-08T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id, topic_query_id, bill_uid FROM intermediate.int_topic_bill_match ORDER BY 1, 3")
        assert cur.fetchall() == [(100003, "str-renamed", "b2")]
        cur.execute("SELECT topic_id FROM intermediate.int_topic_bill_match_scan ORDER BY 1")
        assert cur.fetchall() == [(100003,), (100018,), (100099,)]

    # Removing topic 100099 prunes it from the scan log too
    with bill_match_conn.cursor() as cur:
        cur.execute("DELETE FROM curated_topics WHERE topic_id = 100099")
    bill_match_conn.commit()
    _run_incremental(bill_match_conn, full_scan=False, run_started_at="2026-12-09T00:00:00Z")
    with bill_match_conn.cursor() as cur:
        cur.execute("SELECT topic_id FROM intermediate.int_topic_bill_match_scan ORDER BY 1")
        assert cur.fetchall() == [(100003,), (100018,)]
