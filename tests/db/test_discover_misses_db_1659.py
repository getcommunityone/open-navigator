"""#1659: run discover-misses total-equals-badge and status classification checks in CI.

Uses a disposable database ending in ``_test`` inside the throwaway ``seeded_db``
Postgres cluster (``tests/db/conftest.py``, enforced in CI via ``REQUIRE_DB_TESTS=1``),
never touching any live warehouse database.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime

import psycopg2
import pytest

from api.batch_jobs import discover_misses as dm
from api.batch_jobs.batch_job_db import pipeline_stage_report
from tests.test_failure_grid_800 import is_disposable_dsn


def _seed_fixture(conn, *, include_checked_col: bool = True) -> None:
    checked_ddl = "channel_checked_at timestamptz," if include_checked_col else ""
    with conn.cursor() as cur:
        cur.execute("DROP SCHEMA IF EXISTS bronze CASCADE; CREATE SCHEMA bronze;")
        cur.execute("DROP SCHEMA IF EXISTS intermediate CASCADE; CREATE SCHEMA intermediate;")
        cur.execute(
            f"""
            CREATE TABLE bronze.bronze_jurisdictions_counties_scraped (
                usps text,
                geoid text,
                homepage_url text,
                discovered_at timestamptz,
                {checked_ddl}
                youtube_channel_id text,
                youtube_channel_url text,
                payload jsonb
            );
            CREATE TABLE bronze.bronze_jurisdictions_municipalities_scraped (
                usps text,
                geoid text,
                homepage_url text,
                discovered_at timestamptz,
                {checked_ddl}
                youtube_channel_id text,
                youtube_channel_url text,
                payload jsonb
            );
            CREATE TABLE intermediate.int_jurisdictions (
                jurisdiction_id text PRIMARY KEY,
                geoid text,
                state_code text,
                name text
            );
            CREATE TABLE bronze.bronze_event_youtube (
                video_id text PRIMARY KEY,
                jurisdiction_id text,
                state_code text,
                last_updated timestamptz,
                transcript_download_at timestamptz,
                transcript_file_error text,
                policy_analysis_at timestamptz,
                policy_analysis_error text,
                policy_report_at timestamptz,
                policy_report_error text,
                policy_analysis_full_at timestamptz,
                policy_analysis_full_error text,
                policy_report_full_at timestamptz,
                policy_report_full_error text
            );
            CREATE TABLE bronze.bronze_event_youtube_transcript (
                video_id text PRIMARY KEY,
                created_at timestamptz,
                last_updated timestamptz
            );
            """
        )

        # Canonical jurisdictions (including two sharing geoid 01073 to exercise LIMIT 1 on all-cohort).
        cur.executemany(
            "INSERT INTO intermediate.int_jurisdictions (jurisdiction_id, geoid, state_code, name) VALUES (%s, %s, %s, %s)",
            [
                ("county_01073", "01073", "AL", "Jefferson County"),
                ("county_01073_dup", "01073", "AL", "Jefferson County Duplicate"),
                ("county_01125", "01125", "AL", "Tuscaloosa County"),
                ("county_13121", "13121", "GA", "Fulton County"),
                ("county_51107", "51107", "VA", "Loudoun County"),
                ("muni_0177256", "0177256", "AL", "Tuscaloosa"),
                ("muni_1304000", "1304000", "GA", "Atlanta"),
                ("muni_5157000", "5157000", "VA", "Norfolk"),
                ("muni_4805000", "4805000", "TX", "Austin"),
            ],
        )

        ts1 = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
        ts2 = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)

        # Scraped counties covering all 4 miss statuses + 1 found channel + 1 outside pipeline states (TX).
        counties_rows = [
            # AL 01073 -> never_searched (checked=None, checks=0)
            ("AL", "01073", "https://jccal.org", ts1, None, None, None,
             json.dumps({"jurisdiction": {"name": "Jefferson County"}})),
            # AL 01125 -> found channel (must NOT be counted as miss)
            ("AL", "01125", "https://tuscco.com", ts1, ts2, "UC_TUSCCO", None,
             json.dumps({"jurisdiction": {"name": "Tuscaloosa County"}})),
            # GA 13121 -> candidates_unaccepted (checks>0, youtube_channels non-empty)
            ("GA", "13121", "https://fultoncountyga.gov", ts1, ts2, "", "",
             json.dumps({
                 "jurisdiction": {"name": "Fulton County"},
                 "youtube_channels": [{"channel_id": "UC_MAYBE"}],
                 "youtube_channel_checks": [{"step": "homepage"}],
             })),
            # VA 51107 -> site_error (checked, no candidates, homepage_rescan_error set)
            ("VA", "51107", "https://loudoun.gov", ts1, ts2, None, None,
             json.dumps({
                 "jurisdiction": {"name": "Loudoun County"},
                 "youtube_channel_checks": [{"step": "homepage"}],
                 "homepage_rescan_error": "HTTP 403 Forbidden",
             })),
        ]

        # Scraped municipalities covering searched_no_match, site_error (via 'error'), found via URL, and TX.
        muni_rows = [
            # AL 0177256 -> searched_no_match (checked, checks>0, no candidates, no error)
            ("AL", "0177256", "https://tuscaloosa.com", ts1, ts2, None, None,
             json.dumps({
                 "jurisdiction": {"name": "Tuscaloosa"},
                 "youtube_channel_checks": [{"step": "search"}],
             })),
            # GA 1304000 -> found via youtube_channel_url only (must NOT be counted as miss)
            ("GA", "1304000", "https://atlantaga.gov", ts1, ts2, None, "https://youtube.com/@atlanta",
             json.dumps({"jurisdiction": {"name": "Atlanta"}})),
            # VA 5157000 -> site_error via payload->>'error'
            ("VA", "5157000", "https://norfolk.gov", ts1, ts2, None, None,
             json.dumps({
                 "jurisdiction": {"name": "Norfolk"},
                 "youtube_channel_checks": [{"step": "homepage"}],
                 "error": "TLS handshake failed",
             })),
            # TX 4805000 -> never_searched, but TX has NO attempted videos in bronze_event_youtube
            ("TX", "4805000", "https://austintexas.gov", ts1, None, None, None,
             json.dumps({"jurisdiction": {"name": "Austin"}})),
        ]

        if include_checked_col:
            insert_sql = (
                "INSERT INTO bronze.bronze_jurisdictions_{entity}_scraped "
                "(usps, geoid, homepage_url, discovered_at, channel_checked_at, "
                "youtube_channel_id, youtube_channel_url, payload) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)"
            )
            cur.executemany(insert_sql.format(entity="counties"), counties_rows)
            cur.executemany(insert_sql.format(entity="municipalities"), muni_rows)
        else:
            insert_sql = (
                "INSERT INTO bronze.bronze_jurisdictions_{entity}_scraped "
                "(usps, geoid, homepage_url, discovered_at, "
                "youtube_channel_id, youtube_channel_url, payload) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)"
            )
            cur.executemany(
                insert_sql.format(entity="counties"),
                [r[:4] + r[5:] for r in counties_rows],
            )
            cur.executemany(
                insert_sql.format(entity="municipalities"),
                [r[:4] + r[5:] for r in muni_rows],
            )

        # AL, GA, VA have attempted YouTube videos; TX does not.
        cur.executemany(
            """
            INSERT INTO bronze.bronze_event_youtube
                (video_id, jurisdiction_id, state_code, transcript_download_at, transcript_file_error)
            VALUES (%s, %s, %s, %s, %s)
            """,
            [
                ("v_al", "muni_0177256", "AL", ts2, None),
                ("v_ga", "county_13121", "GA", None, "captions disabled"),
                ("v_va", "county_51107", "VA", ts2, None),
            ],
        )
        cur.execute(
            "INSERT INTO bronze.bronze_event_youtube_transcript (video_id, created_at, last_updated) "
            "VALUES ('v_al', %s, %s)",
            (ts2, ts2),
        )
    conn.commit()


@pytest.fixture
def disposable_conn(seeded_db: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    db_name = "discover_misses_1659_test"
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
            _seed_fixture(conn, include_checked_col=True)
            monkeypatch.setattr(
                "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
                lambda _conn: {
                    "county_01073",
                    "county_01125",  # found channel: verifies cohort JOIN excludes done rows
                    "county_13121",
                    "county_51107",
                    "muni_0177256",
                },
            )
            monkeypatch.setattr("api.batch_jobs.cohorts.PRIORITY_STATE_CODES", ("AL", "GA"))
            yield conn
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        admin.close()


@pytest.mark.db
@pytest.mark.parametrize("cohort", ["data_centers", "priority", None])
def test_total_equals_discover_badge_across_cohorts_and_states(disposable_conn, cohort) -> None:
    report = pipeline_stage_report(disposable_conn, cohort=cohort)
    badge = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "ALL")
    out = dm.discover_misses(disposable_conn, cohort=cohort, limit=50)

    assert out["total"] == badge["failed"]
    assert out["total"] > 0
    assert sum(out["status_counts"].values()) == out["total"]
    assert sum(out["entity_counts"].values()) == out["total"]

    for st in report["states"]:
        row = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == st)
        state_out = dm.discover_misses(disposable_conn, cohort=cohort, state=st, limit=50)
        assert state_out["total"] == row["failed"]


@pytest.mark.db
def test_all_four_statuses_and_found_channels_classified(disposable_conn) -> None:
    out = dm.discover_misses(disposable_conn, cohort=None, limit=50)
    by_geoid = {r["geoid"]: r for r in out["rows"]}

    # Found channels (Tuscaloosa County via channel_id, Atlanta via channel_url) and non-pipeline TX excluded.
    assert set(by_geoid) == {"01073", "13121", "51107", "0177256", "5157000"}
    # Shared-geoid AL 01073 must not be duplicated on the all-cohort path (LIMIT 1).
    assert out["total"] == 5

    assert by_geoid["01073"]["status"] == "never_searched"
    assert by_geoid["13121"]["status"] == "candidates_unaccepted"
    assert by_geoid["13121"]["candidate_count"] == 1
    assert by_geoid["51107"]["status"] == "site_error"
    assert by_geoid["51107"]["last_error"] == "HTTP 403 Forbidden"
    assert by_geoid["5157000"]["status"] == "site_error"
    assert by_geoid["5157000"]["last_error"] == "TLS handshake failed"
    assert by_geoid["0177256"]["status"] == "searched_no_match"
    assert by_geoid["0177256"]["checks_count"] == 1

    assert out["status_counts"] == {
        "never_searched": 1,
        "candidates_unaccepted": 1,
        "site_error": 2,
        "searched_no_match": 1,
    }
    assert out["entity_counts"] == {
        "counties": 3, "cities": 2, "townships": 0, "school_districts": 0, "special_districts": 0,
    }


@pytest.mark.db
def test_filters_and_search_narrow_rows(disposable_conn) -> None:
    counties = dm.discover_misses(disposable_conn, cohort="priority", entity="counties", limit=20)
    assert counties["total"] == counties["entity_counts"]["counties"] == 2
    assert all(r["entity"] == "counties" for r in counties["rows"])

    errors = dm.discover_misses(disposable_conn, cohort=None, status="site_error", limit=20)
    assert errors["total"] == 2
    assert all(r["status"] == "site_error" for r in errors["rows"])

    # Search escapes % and _ literally (unescaped % would match all 5 rows; unescaped _ would match 'Fulton County').
    assert dm.discover_misses(disposable_conn, cohort=None, q="%", limit=20)["total"] == 0
    assert dm.discover_misses(disposable_conn, cohort=None, q="Fulton_County", limit=20)["total"] == 0
    matched = dm.discover_misses(disposable_conn, cohort=None, q="fulton", limit=20)
    assert matched["total"] == 1
    assert matched["rows"][0]["geoid"] == "13121"


@pytest.mark.db
def test_optional_channel_checked_at_column_absent(disposable_conn) -> None:
    _seed_fixture(disposable_conn, include_checked_col=False)
    out = dm.discover_misses(disposable_conn, cohort=None, limit=50)
    by_geoid = {r["geoid"]: r for r in out["rows"]}

    assert out["total"] == 5
    assert by_geoid["01073"]["status"] == "never_searched"
    assert by_geoid["13121"]["status"] == "candidates_unaccepted"
    assert by_geoid["51107"]["status"] == "site_error"
    assert by_geoid["0177256"]["status"] == "searched_no_match"
    assert all(r["last_checked_at"] == "" for r in out["rows"])
