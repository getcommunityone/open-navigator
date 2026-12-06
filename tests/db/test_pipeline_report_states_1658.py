"""#1658: pipeline_report_states matches pipeline_stage_report["states"] on Postgres."""

from __future__ import annotations

import psycopg2
import pytest

from api.batch_jobs.batch_job_db import pipeline_report_states, pipeline_stage_report


@pytest.mark.db
def test_pipeline_report_states_matches_stage_report(
    seeded_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_name = "test_pipeline_report_states_1658"
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
            cur.execute(f"CREATE DATABASE {db_name}")

        test_dsn = seeded_db.replace("/postgres?", f"/{db_name}?")
        conn = psycopg2.connect(test_dsn)
        try:
            with conn.cursor() as cur:
                cur.execute("CREATE SCHEMA bronze;")
                cur.execute("CREATE SCHEMA intermediate;")
                cur.execute(
                    """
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
                    INSERT INTO bronze.bronze_event_youtube
                        (video_id, jurisdiction_id, state_code, transcript_download_at, transcript_file_error)
                    VALUES
                        ('v_al', 'tuscaloosa_0177256', 'AL', NOW(), NULL),
                        ('v_ga', 'fulton_13121', 'GA', NULL, 'no captions'),
                        ('v_tx_unattempted', 'travis_48453', 'TX', NULL, NULL),
                        ('v_unknown', 'unknown_00000', '??', NOW(), NULL),
                        ('v_blank', 'blank_00000', '', NOW(), NULL),
                        ('v_null', 'null_00000', NULL, NOW(), NULL),
                        ('v_va', 'loudoun_51107', 'VA', NOW(), NULL);
                    INSERT INTO bronze.bronze_event_youtube_transcript (video_id, created_at, last_updated)
                    VALUES ('v_al', NOW(), NOW());
                    """
                )
                conn.commit()

            monkeypatch.setattr(
                "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
                lambda _conn: {"tuscaloosa_0177256", "loudoun_51107", "travis_48453"},
            )
            monkeypatch.setattr("api.batch_jobs.cohorts.PRIORITY_STATE_CODES", ("AL", "GA"))

            for cohort, expected in (
                (None, ["AL", "GA", "VA"]),
                ("priority", ["AL", "GA"]),
                ("data_centers", ["AL", "VA"]),
            ):
                states = pipeline_report_states(conn, cohort=cohort)
                report = pipeline_stage_report(conn, cohort=cohort)
                assert states == expected
                assert states == report["states"]

            monkeypatch.setattr(
                "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
                lambda _conn: set(),
            )
            assert pipeline_report_states(conn, cohort="data_centers") == []
            assert pipeline_stage_report(conn, cohort="data_centers")["states"] == []
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        admin.close()
