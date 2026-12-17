"""facility_care_link (#2897): the rendered dbt model serves only fresh, allowed, https:// links, one per facility and kind.

Real Postgres (tests/db/conftest.py). Rows are test-only stand-ins: no real facility, link or phone number.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_SQL = REPO_ROOT / "dbt_project/models/marts/facility_care_link.sql"


def _render(path: Path) -> str:
    return jinja2.Environment().from_string(path.read_text(encoding="utf-8")).render(
        config=lambda **_kwargs: "", ref=lambda name: f"tmp_{name}"
    )


@pytest.mark.db
def test_only_fresh_allowed_https_links_are_served(seeded_db: str) -> None:
    today = date.today()
    fresh, stale = today - timedelta(days=10), today - timedelta(days=181)
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, state_code text, state_name text);
                CREATE TEMP TABLE tmp_facility_care_link_seed (
                    ccn text, facility_name text, jurisdiction_id text, link_kind text, url_or_phone text,
                    publisher text, checked_on date, third_party_terms_allow_link boolean, notes text
                );
                """
            )
            cur.execute("INSERT INTO tmp_jurisdictions VALUES ('testville_zz', 'ZZ', 'Testland')")
            cur.executemany(
                "INSERT INTO tmp_facility_care_link_seed VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [
                    ("990001", "Test Hospital", "testville_zz", "er_wait", "https://example.test/er", "facility", fresh, None, None),
                    ("990001", "Test Hospital", "testville_zz", "phone", "555-0100", "facility", fresh, None, None),
                    ("990001", "Test Hospital", "testville_zz", "online_check_in", "https://example.test/in", "health_system", stale, None, "stale"),
                    (None, "Test Clinic", "testville_zz", "urgent_wait", "https://example.test/third", "third_party", fresh, None, "terms not read"),
                    (None, "Test Clinic", "testville_zz", "find_care_schedule", "https://example.test/other", "third_party", fresh, True, None),
                    (None, "Test Clinic", "testville_zz", "patient_portal_public", "http://example.test/portal", "facility", fresh, None, "not https"),
                    (None, "Elsewhere Clinic", "nowhere_zz", "phone", "555-0199", "facility", fresh, None, "unknown place"),
                ],
            )
            cur.execute(f"CREATE TEMP TABLE tmp_out AS {_render(MODEL_SQL)}")
            cur.execute("SELECT facility_name, link_kind, state_code, state FROM tmp_out ORDER BY facility_name, link_kind")
            assert cur.fetchall() == [
                ("Test Clinic", "find_care_schedule", "ZZ", "Testland"),
                ("Test Hospital", "er_wait", "ZZ", "Testland"),
                ("Test Hospital", "phone", "ZZ", "Testland"),
            ]
            cur.execute("SELECT count(DISTINCT facility_care_link_id), count(*) FROM tmp_out")
            assert cur.fetchone() == (3, 3)
    finally:
        conn.close()
