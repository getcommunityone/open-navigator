"""Regression tests (#1308): ended sessions are closed in int_bills__session_span and
Virginia/Nevada chaptered bills resolve as enacted in topic_legislation_bill."""
from __future__ import annotations

import re
from pathlib import Path

import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SESSION_SPAN_SQL = REPO_ROOT / "dbt_project/models/intermediate/int_bills__session_span.sql"
BILL_MART_SQL = REPO_ROOT / "dbt_project/models/marts/topic_legislation_bill.sql"


def _strip_jinja_config(sql: str) -> str:
    return re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", sql, flags=re.DOTALL)


@pytest.mark.db
def test_int_bills_session_span_closes_ended_regular_sessions(seeded_db: str) -> None:
    """GA 2023_24 (even with a stray 2026 action) and OK 2025 close once a newer regular session exists,
    while WI 2025 (no 2026 regular session) and VA 2026S1 (concurrent special session) stay open."""
    raw = _strip_jinja_config(SESSION_SPAN_SQL.read_text(encoding="utf-8"))
    sql = raw.replace("{{ ref('stg_openstates__bill') }}", "tmp_stg_bill")

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_stg_bill (
                    state_code text,
                    session_identifier text,
                    first_action_date date,
                    year integer
                );
                INSERT INTO tmp_stg_bill VALUES
                    -- GA 2023_24 has a stray backfilled 2026 bill, but GA 2025_26 is a newer regular session
                    ('GA', '2023_24', '2023-01-10', 2024),
                    ('GA', '2023_24', '2023-02-01', 2026),
                    ('GA', '2025_26', '2025-01-13', 2026),
                    -- OK 2025 and OK 2026 both opened pre-filing in 2025, but 2026 is the newer regular session
                    ('OK', '2025', '2025-01-15', 2026),
                    ('OK', '2026', '2025-12-10', 2026),
                    -- WI 2025 is the current biennial session (no 2026 regular session exists)
                    ('WI', '2025', '2025-01-08', 2026),
                    -- VA 2026 regular + VA 2026S1 concurrent special session stay open
                    ('VA', '2026', '2025-12-01', 2026),
                    ('VA', '2026S1', '2026-03-01', 2026);
                """
            )
            cur.execute(sql)
            rows = {(r[0], r[1]): r[5] for r in cur.fetchall()}

        assert rows[("GA", "2023_24")] is True
        assert rows[("GA", "2025_26")] is False
        assert rows[("OK", "2025")] is True
        assert rows[("OK", "2026")] is False
        assert rows[("WI", "2025")] is False
        assert rows[("VA", "2026")] is False
        assert rows[("VA", "2026S1")] is False
    finally:
        conn.close()


@pytest.mark.db
def test_topic_legislation_bill_enacted_regex_catches_va_and_nv_chapters(seeded_db: str) -> None:
    """Virginia Acts of Assembly Chapter text (CHAP0567) and Nevada Chapter 20. match the enacted rule."""
    text = BILL_MART_SQL.read_text(encoding="utf-8")
    m = re.search(r"coalesce\(c\.latest_action_description, ''\) ~\* '([^']+)'", text)
    assert m, "could not locate enacted regex in topic_legislation_bill.sql"
    enacted_re = m.group(1)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            for desc in (
                "Acts of Assembly Chapter text (CHAP0567)",
                "Acts of Assembly Chapter text (CHAP0623)",
                "Chapter 20.",
                "Signed by Governor",
            ):
                cur.execute("SELECT %s ~* %s", (desc, enacted_re))
                assert cur.fetchone()[0] is True, f"expected enacted match for {desc!r}"

            for desc in (
                "Senate Read and Referred",
                "Passed House",
                "Signed by the Speaker",
            ):
                cur.execute("SELECT %s ~* %s", (desc, enacted_re))
                assert cur.fetchone()[0] is False, f"unexpected enacted match for {desc!r}"
    finally:
        conn.close()
