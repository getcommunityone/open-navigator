"""#1998: event_youtube_with_jurisdiction + event_policy_decision guard out-of-range event_date."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EYWJ_SQL = REPO_ROOT / "dbt_project/models/marts/event_youtube_with_jurisdiction.sql"
EPD_SQL = REPO_ROOT / "dbt_project/models/marts/event_policy_decision.sql"
ASSERT_SQL = REPO_ROOT / "dbt_project/tests/assert_event_policy_decision_event_date_valid.sql"


def _render(path: Path) -> str:
    env = jinja2.Environment()
    raw = path.read_text(encoding="utf-8")
    return env.from_string(raw).render(
        config=lambda **_kwargs: "",
        source=lambda _src, name: f"tmp_{name}",
        ref=lambda name: f"tmp_{name}",
        gold_pk_post_hook=lambda _col: "",
        heal_jurisdiction_name=lambda col, _a, fallback: f"coalesce({fallback}, {col})",
    )


@pytest.mark.db
def test_event_policy_decision_guards_future_and_pre1990_dates(seeded_db: str) -> None:
    eywj_sql = _render(EYWJ_SQL)
    epd_sql = _render(EPD_SQL)
    assert_sql = _render(ASSERT_SQL)

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_bronze_event_youtube (
                    id int,
                    event_id text,
                    video_id text,
                    event_date date,
                    event_time text,
                    title text,
                    description text,
                    jurisdiction_id text,
                    jurisdiction_name text,
                    jurisdiction_type text,
                    city text,
                    state_code text,
                    state text,
                    meeting_type text,
                    location text,
                    location_description text,
                    channel_id text,
                    channel_url text,
                    channel_type text,
                    video_url text,
                    view_count int,
                    duration_minutes int,
                    like_count int,
                    language text,
                    datasource text,
                    datasource_id text,
                    published_at timestamptz,
                    loaded_at timestamptz,
                    last_updated timestamptz,
                    audio_downloaded_at timestamptz,
                    audio_file_path text,
                    audio_file_size_mb double precision,
                    transcript_download_at timestamptz,
                    transcript_file_path text,
                    transcript_file_size int,
                    transcript_file_error text,
                    transcript_download_attempts int,
                    policy_analysis_at timestamptz,
                    policy_analysis_error text,
                    policy_analysis_path text,
                    policy_report_at timestamptz,
                    policy_report_error text,
                    policy_report_path text
                );
                CREATE TEMP TABLE tmp_int_youtube_gated_channel (channel_id text);
                CREATE TEMP TABLE tmp_int_event_youtube__jurisdiction_resolved (
                    video_id text,
                    jurisdiction_id text,
                    jurisdiction_name text,
                    jurisdiction_type text,
                    state_code text,
                    state text
                );
                CREATE TEMP TABLE tmp_jurisdictions (
                    jurisdiction_id text,
                    name text,
                    jurisdiction_category text,
                    geoid text,
                    state_code text,
                    state_name text
                );
                INSERT INTO tmp_jurisdictions VALUES
                    ('dover_2517405', 'Dover', 'municipality', '2517405', 'MA', 'Massachusetts'),
                    ('lee_13177', 'Lee County', 'county', '13177', 'GA', 'Georgia'),
                    ('northport_0155200', 'Northport', 'municipality', '0155200', 'AL', 'Alabama'),
                    ('auburn_5303180', 'Auburn', 'municipality', '5303180', 'WA', 'Washington'),
                    ('granger_school_district_5303180', 'Granger School District', 'school_district', '5303180', 'WA', 'Washington');
                CREATE TEMP TABLE tmp_int_youtube__attribution_override (
                    video_id text,
                    jurisdiction_id text,
                    jurisdiction_name text,
                    jurisdiction_type text,
                    state_code text,
                    state text,
                    city text
                );
                -- #2049: a transcript's own date is the fallback, with the same bounds.
                CREATE TEMP TABLE tmp_event_documents (video_id text, event_date date);
                INSERT INTO tmp_event_documents VALUES
                    ('ZOemQ_no_pub', DATE '2926-03-16'),
                    ('6Ny1baTqiKI', DATE '1010-08-24'),
                    ('valid_vid', DATE '2026-03-15'),
                    ('bad_pub_vid', DATE '2026-03-16');
                CREATE TEMP TABLE tmp_int_recorded_meeting (
                    video_id text, jurisdiction_id text, jurisdiction_name text, jurisdiction_type text,
                    state_code text, state text
                );
                CREATE TEMP TABLE tmp_stg_policy_decisions (
                    extraction_key text,
                    source_event_id text,
                    video_id text,
                    decision_id text,
                    subject_id text,
                    headline text,
                    outcome text,
                    primary_theme text,
                    legislation_refs jsonb,
                    vote_tally jsonb,
                    source_ai_model text,
                    extracted_at timestamptz
                );

                INSERT INTO tmp_bronze_event_youtube
                    (id, event_id, video_id, event_date, title, jurisdiction_id, jurisdiction_name,
                     jurisdiction_type, state_code, state, channel_id, published_at)
                VALUES
                    (1, 'e1', 'ZOemQ_WclcI', DATE '2926-03-16',
                     'North Sherborn District Water Sewer Commission Meeting March 16, 2926',
                     'dover_2517405', 'Dover', 'municipality', 'MA', 'Massachusetts', 'UC1',
                     TIMESTAMPTZ '2026-04-03 12:00:00+00'),
                    (2, 'e2', 'ZOemQ_no_pub', DATE '2926-03-16',
                     'Meeting March 16, 2926 (no upload date)',
                     'dover_2517405', 'Dover', 'municipality', 'MA', 'Massachusetts', 'UC1',
                     NULL),
                    (3, 'e3', '6Ny1baTqiKI', DATE '1010-08-24',
                     'Lee County BoC Meeting August 24 1010 Part 1',
                     'lee_13177', 'Lee County', 'county', 'GA', 'Georgia', 'UC2',
                     NULL),
                    (4, 'e4', 'valid_vid', DATE '2026-03-16',
                     'Regular Meeting March 16, 2026',
                     'dover_2517405', 'Dover', 'municipality', 'MA', 'Massachusetts', 'UC1',
                     TIMESTAMPTZ '2026-03-17 12:00:00+00'),
                    (5, 'e5', 'bad_pub_vid', DATE '2926-03-16',
                     'Meeting March 16, 2926 (bad published_at)',
                     'dover_2517405', 'Dover', 'municipality', 'MA', 'Massachusetts', 'UC1',
                     TIMESTAMPTZ '1970-01-01 00:00:00+00'),
                    (6, 'e6', 'pre1990_with_pub', DATE '1010-08-24',
                     'Lee County BoC Meeting August 24 1010 Part 2',
                     'lee_13177', 'Lee County', 'county', 'GA', 'Georgia', 'UC2',
                     TIMESTAMPTZ '2010-08-25 12:00:00+00'),
                    (7, 'e7', 'legacy_city', DATE '2026-03-16',
                     'Northport council',
                     'municipality_0155200', 'Northport', 'municipality', 'AL', 'Alabama', 'UC3',
                     TIMESTAMPTZ '2026-03-17 12:00:00+00'),
                    (8, 'e8', 'legacy_shared', DATE '2026-03-16',
                     'Auburn council',
                     'municipality_5303180', 'Auburn', 'municipality', 'WA', 'Washington', 'UC4',
                     TIMESTAMPTZ '2026-03-17 12:00:00+00'),
                    (9, 'e9', 'legacy_unknown', DATE '2026-03-16',
                     'Unknown place',
                     'not_a_place', 'Nowhere', 'municipality', 'AL', 'Alabama', 'UC5',
                     TIMESTAMPTZ '2026-03-17 12:00:00+00');

                INSERT INTO tmp_stg_policy_decisions VALUES
                    ('k1', 's1', 'ZOemQ_WclcI', 'd1', NULL, 'Bylaw Revisions', 'approved', NULL, NULL, NULL, 'gemini', NOW()),
                    ('k2', 's2', 'ZOemQ_no_pub', 'd2', NULL, 'Water Regulations', 'approved', NULL, NULL, NULL, 'gemini', NOW()),
                    ('k3', 's3', '6Ny1baTqiKI', 'd3', NULL, 'Library Conference Center', 'approved', NULL, NULL, NULL, 'gemini', NOW()),
                    ('k4', 's4', 'valid_vid', 'd4', NULL, 'Budget Adoption', 'approved', NULL, NULL, NULL, 'gemini', NOW()),
                    ('k5', 's5', 'bad_pub_vid', 'd5', NULL, 'Bad Published Fallback', 'approved', NULL, NULL, NULL, 'gemini', NOW()),
                    ('k6', 's6', 'pre1990_with_pub', 'd6', NULL, 'Pre-1990 Fallback', 'approved', NULL, NULL, NULL, 'gemini', NOW());
                """
            )
            cur.execute(f"CREATE TEMP VIEW tmp_event_youtube_with_jurisdiction AS {eywj_sql}")
            cur.execute(
                """
                SELECT video_id, jurisdiction_id
                FROM tmp_event_youtube_with_jurisdiction
                WHERE video_id IN ('legacy_city', 'legacy_shared', 'legacy_unknown')
                ORDER BY video_id
                """
            )
            # #2924: a legacy city id follows the census type, not a school district
            # that happens to share the geoid. An id with no live row is null.
            assert dict(cur.fetchall()) == {
                "legacy_city": "northport_0155200",
                "legacy_shared": "auburn_5303180",
                "legacy_unknown": None,
            }
            cur.execute(f"CREATE TEMP TABLE tmp_event_policy_decision AS {epd_sql}")

            cur.execute("SELECT video_id, event_date FROM tmp_event_policy_decision")
            dates = dict(cur.fetchall())
            assert dates == {
                "ZOemQ_WclcI": dt.date(2026, 4, 3),
                "ZOemQ_no_pub": None,
                "6Ny1baTqiKI": None,
                "valid_vid": dt.date(2026, 3, 16),
                "bad_pub_vid": dt.date(2026, 3, 16),
                "pre1990_with_pub": dt.date(2010, 8, 25),
            }

            # The singular dbt test must pass (0 rows) on the guarded mart output.
            cur.execute(assert_sql)
            assert cur.fetchall() == []

            # And the singular dbt test must catch both future (2926) and pre-1990 (1010) dates if present.
            cur.execute(
                """
                UPDATE tmp_event_policy_decision
                SET event_date = DATE '2926-03-16'
                WHERE video_id = 'ZOemQ_WclcI';
                UPDATE tmp_event_policy_decision
                SET event_date = DATE '1010-08-24'
                WHERE video_id = '6Ny1baTqiKI';
                """
            )
            cur.execute(assert_sql)
            flagged = {r[1]: r[2] for r in cur.fetchall()}
            assert flagged == {
                "ZOemQ_WclcI": dt.date(2926, 3, 16),
                "6Ny1baTqiKI": dt.date(1010, 8, 24),
            }
    finally:
        conn.close()
