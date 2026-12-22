"""#3072: Discover counts counties, cities, towns/townships, and school districts from public.jurisdictions.

Verifies that:
- All four government types appear in the Discover breakdown (``counties``, ``cities``,
  ``townships``, ``school_districts``) and sum back to the combined total.
- Non-government CDPs and statistical townships (``is_government = false``, no
  ``website_url``, no known channel) are excluded from the denominator.
- A jurisdiction with ``website_url`` or a known channel (scraped or ``int_events_channels``)
  is included even when ``is_government`` is false.
- ``done`` counts channels from both scraped bronze tables and ``int_events_channels``.
- #4557: special districts, from ``public.special_districts``, come last as a fifth type, with their own scraped
  progress table, in both the badge and its drilldown.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

import psycopg2
import pytest

from api.batch_jobs.batch_job_db import pipeline_stage_report
from tests.test_failure_grid_800 import is_disposable_dsn


def _seed_fixture(conn) -> None:
    now = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
    with conn.cursor() as cur:
        cur.execute("DROP SCHEMA IF EXISTS bronze CASCADE; CREATE SCHEMA bronze;")
        cur.execute("DROP SCHEMA IF EXISTS intermediate CASCADE; CREATE SCHEMA intermediate;")
        cur.execute(
            """
            CREATE TABLE public.jurisdictions (
                jurisdiction_id text PRIMARY KEY,
                jurisdiction_type text NOT NULL,
                state_code text NOT NULL,
                geoid text NOT NULL,
                name text,
                is_government boolean,
                website_url text
            );
            CREATE TABLE intermediate.int_events_channels (
                channel_id text PRIMARY KEY,
                jurisdiction_id text
            );
            CREATE TABLE bronze.bronze_jurisdictions_counties_scraped (
                usps text,
                geoid text,
                discovered_at timestamptz,
                channel_checked_at timestamptz,
                youtube_channel_id text,
                youtube_channel_url text
            );
            CREATE TABLE bronze.bronze_jurisdictions_municipalities_scraped (
                usps text,
                geoid text,
                discovered_at timestamptz,
                channel_checked_at timestamptz,
                youtube_channel_id text,
                youtube_channel_url text
            );
            CREATE TABLE public.special_districts (
                jurisdiction_id varchar PRIMARY KEY,
                census_gov_id varchar,
                name varchar,
                state_code varchar,
                website_url varchar
            );
            CREATE TABLE bronze.bronze_jurisdictions_special_districts_scraped (
                usps varchar(2),
                geoid varchar(20),
                discovered_at timestamptz,
                channel_checked_at timestamptz,
                youtube_channel_id text,
                youtube_channel_url text,
                homepage_url text,
                payload jsonb,
                PRIMARY KEY (usps, geoid)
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

        # Ensure AL surfaces as a candidate state in pipeline_stage_report.
        cur.execute(
            """
            INSERT INTO bronze.bronze_event_youtube (video_id, jurisdiction_id, state_code, transcript_download_at)
            VALUES ('vid_al_1', 'county_01073', 'AL', %s)
            """,
            (now,),
        )

        cur.executemany(
            """
            INSERT INTO public.jurisdictions
                (jurisdiction_id, jurisdiction_type, state_code, geoid, name, is_government, website_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            [
                # Counties: 2 governments, 1 has scraped channel
                ("county_01073", "county", "AL", "01073", "Jefferson County", True, "https://jccal.org"),
                ("county_01125", "county", "AL", "01125", "Tuscaloosa County", True, None),
                # Cities: 1 incorporated city (no channel) + 1 non-gov CDP (excluded!)
                ("city_0177256", "city", "AL", "0177256", "Tuscaloosa", True, "https://tuscaloosa.com"),
                ("cdp_0199999", "city", "AL", "0199999", "Unincorporated CDP", False, None),
                # Townships: 1 government township (no channel) + 1 statistical township (excluded!)
                ("town_0188881", "town", "AL", "0188881", "Example Township", True, None),
                ("town_0188882", "town", "AL", "0188882", "Statistical Township", False, None),
                # School districts: 1 independent (channel in int_events_channels),
                # 1 dependent with website (included, not done), 1 dependent without website/channel (excluded!)
                ("sd_0100001", "school_district", "AL", "0100001", "Birmingham City Schools", True, None),
                ("sd_0100002", "school_district", "AL", "0100002", "Dependent SD With Site", False, "https://sd.edu"),
                ("sd_0100003", "school_district", "AL", "0100003", "Dependent SD No Site", False, None),
            ],
        )

        cur.execute(
            """
            INSERT INTO bronze.bronze_jurisdictions_counties_scraped
                (usps, geoid, discovered_at, channel_checked_at, youtube_channel_id)
            VALUES ('AL', '01073', %s, %s, 'UC_JEFFERSON')
            """,
            (now, now),
        )
        cur.execute(
            """
            INSERT INTO intermediate.int_events_channels (channel_id, jurisdiction_id)
            VALUES ('UC_BHAM_SD', 'sd_0100001'), ('UC_WATER', 'special_district_01401000100000')
            """
        )
        # Special districts (#4557): one with a known channel (done), one searched with nothing found.
        cur.execute(
            """
            INSERT INTO public.special_districts (jurisdiction_id, census_gov_id, name, state_code, website_url)
            VALUES ('special_district_01401000100000', '01401000100000', 'Jefferson Water Works', 'AL',
                    'https://water.example'),
                   ('special_district_01401000200000', '01401000200000', 'Tuscaloosa Housing Authority', 'AL', NULL)
            """
        )
        cur.execute(
            """
            INSERT INTO bronze.bronze_jurisdictions_special_districts_scraped (usps, geoid, channel_checked_at)
            VALUES ('AL', '01401000200000', %s)
            """,
            (now,),
        )
    conn.commit()


@pytest.fixture
def disposable_conn(seeded_db: str) -> Iterator[object]:
    db_name = "discover_gov_types_3072_test"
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
            _seed_fixture(conn)
            yield conn
        finally:
            conn.close()
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {db_name}")
        admin.close()


@pytest.mark.db
def test_discover_counts_all_four_gov_types_and_excludes_non_govs(disposable_conn) -> None:
    report = pipeline_stage_report(disposable_conn)
    al_disc = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "AL")
    by_entity = {b["entity"]: b for b in al_disc["breakdown"]}

    assert list(by_entity.keys()) == ["counties", "cities", "townships", "school_districts", "special_districts"]
    assert by_entity["counties"] == {"entity": "counties", "done": 1, "total": 2, "failed": 1}
    assert by_entity["cities"] == {"entity": "cities", "done": 0, "total": 1, "failed": 1}
    assert by_entity["townships"] == {"entity": "townships", "done": 0, "total": 1, "failed": 1}
    assert by_entity["school_districts"] == {"entity": "school_districts", "done": 1, "total": 2, "failed": 1}
    assert by_entity["special_districts"] == {"entity": "special_districts", "done": 1, "total": 2, "failed": 1}

    assert al_disc["total"] == 8
    assert al_disc["done"] == 3
    assert al_disc["failed"] == 5
    assert (al_disc["searched_none"], al_disc["not_searched"]) == (1, 4)
    assert sum(b["total"] for b in al_disc["breakdown"]) == al_disc["total"]
    assert sum(b["done"] for b in al_disc["breakdown"]) == al_disc["done"]


@pytest.mark.db
def test_discover_misses_drilldown_matches_four_type_badge_3947(disposable_conn) -> None:
    """#3947, #4557: the drilldown behind the Discover badge reads the same five-type denominator."""
    from api.batch_jobs import discover_misses as dm

    report = pipeline_stage_report(disposable_conn)
    badge = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "ALL")
    out = dm.discover_misses(disposable_conn, limit=50)

    assert out["total"] == badge["failed"] == 5
    assert {r["jurisdiction_id"] for r in out["rows"]} == {
        "county_01125", "city_0177256", "town_0188881", "sd_0100002", "special_district_01401000200000",
    }
    assert out["entity_counts"] == {
        "counties": 1, "cities": 1, "townships": 1, "school_districts": 1, "special_districts": 1,
    }
    assert sum(out["status_counts"].values()) == out["total"]
    by_id = {r["jurisdiction_id"]: r for r in out["rows"]}
    # No scraped row and no checks: never searched; the website falls back to public.jurisdictions.
    assert by_id["sd_0100002"]["status"] == "never_searched"
    assert by_id["sd_0100002"]["website_url"] == "https://sd.edu"
    assert by_id["town_0188881"]["name"] == "Example Township"
    special = by_id["special_district_01401000200000"]
    assert (special["name"], special["entity"], special["status"]) == (
        "Tuscaloosa Housing Authority", "special_districts", "searched_no_match",
    )

    al = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "AL")
    assert dm.discover_misses(disposable_conn, state="AL", limit=50)["total"] == al["failed"]

    # Each entity filter narrows to its type; municipalities is an alias for cities.
    for ent in dm.ENTITIES:
        sub = dm.discover_misses(disposable_conn, entity=ent, limit=50)
        assert sub["total"] == 1 and all(r["entity"] == ent for r in sub["rows"])
    alias = dm.discover_misses(disposable_conn, entity="municipalities", limit=50)
    assert [r["jurisdiction_id"] for r in alias["rows"]] == ["city_0177256"]


@pytest.mark.db
def test_discover_misses_cohort_matches_badge_3947(disposable_conn, monkeypatch: pytest.MonkeyPatch) -> None:
    """A cohort narrows the four-type drilldown the same way it narrows the badge."""
    from api.batch_jobs import discover_misses as dm

    monkeypatch.setattr(
        "api.batch_jobs.cohorts.data_center_jurisdiction_ids",
        lambda _conn: {"county_01073", "county_01125", "town_0188881"},
    )
    report = pipeline_stage_report(disposable_conn, cohort="data_centers")
    badge = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "ALL")
    out = dm.discover_misses(disposable_conn, cohort="data_centers", limit=50)
    assert out["total"] == badge["failed"] == 2
    assert {r["jurisdiction_id"] for r in out["rows"]} == {"county_01125", "town_0188881"}


@pytest.mark.db
def test_discover_misses_falls_back_with_the_report_3947(disposable_conn) -> None:
    """When the four-type query fails (an older public.jurisdictions), both fall back to the scraped tables."""
    from api.batch_jobs import discover_misses as dm

    with disposable_conn.cursor() as cur:
        cur.execute("ALTER TABLE public.jurisdictions DROP COLUMN is_government")
        for t in ("counties", "municipalities"):
            cur.execute(f"ALTER TABLE bronze.bronze_jurisdictions_{t}_scraped ADD COLUMN homepage_url text")
            cur.execute(f"ALTER TABLE bronze.bronze_jurisdictions_{t}_scraped ADD COLUMN payload jsonb")
        cur.execute("CREATE TABLE intermediate.int_jurisdictions (jurisdiction_id text, geoid text, state_code text, name text)")
    disposable_conn.commit()

    report = pipeline_stage_report(disposable_conn)
    badge = next(r for r in report["rows"] if r["stage"] == "discover" and r["scope"] == "ALL")
    out = dm.discover_misses(disposable_conn, limit=50)
    assert out["total"] == badge["failed"]


@pytest.mark.db
def test_a_held_video_counts_without_a_dbt_build_4228(disposable_conn) -> None:
    """A place is done once its video is loaded; the rest splits into searched with nothing found and not searched."""
    from api.batch_jobs import discover_misses as dm

    with disposable_conn.cursor() as cur:
        # A video loaded for Tuscaloosa with no channel on the scraped row and none in int_events_channels.
        cur.execute(
            "INSERT INTO bronze.bronze_event_youtube (video_id, jurisdiction_id, state_code)"
            " VALUES ('vid_al_2', 'city_0177256', 'AL')"
        )
        # A platform meeting with a video counts; one with only an agenda doesn't.
        cur.execute("CREATE TABLE bronze.bronze_platform_meeting (jurisdiction_id text, video_url text)")
        cur.execute(
            "INSERT INTO bronze.bronze_platform_meeting VALUES"
            " ('town_0188881', 'https://example.gov/v'), ('sd_0100002', NULL), ('sd_0100002', '')"
        )
        # Tuscaloosa County was searched and nothing was found.
        cur.execute(
            "INSERT INTO bronze.bronze_jurisdictions_counties_scraped (usps, geoid, channel_checked_at)"
            " VALUES ('AL', '01125', now())"
        )
    disposable_conn.commit()

    rows = [r for r in pipeline_stage_report(disposable_conn)["rows"] if r["stage"] == "discover"]
    assert {r["scope"] for r in rows} == {"ALL", "AL"}
    for r in rows:
        # Five types (#4557): the searched special district adds one to searched_none.
        assert (r["total"], r["done"], r["searched_none"], r["not_searched"]) == (8, 5, 2, 1)
        assert r["failed"] == r["searched_none"] + r["not_searched"]

    out = dm.discover_misses(disposable_conn, limit=50)
    assert out["total"] == 3
    assert {r["jurisdiction_id"]: r["status"] for r in out["rows"]} == {
        "county_01125": "searched_no_match",
        "sd_0100002": "never_searched",
        "special_district_01401000200000": "searched_no_match",
    }


@pytest.mark.db
def test_an_old_handle_guess_is_not_a_search_4228(disposable_conn) -> None:
    """Checks recorded without the search stamp stay "not searched yet" in both the row and the list."""
    from api.batch_jobs import discover_misses as dm

    with disposable_conn.cursor() as cur:
        cur.execute("ALTER TABLE bronze.bronze_jurisdictions_municipalities_scraped ADD COLUMN payload jsonb")
        cur.execute(
            "INSERT INTO bronze.bronze_jurisdictions_municipalities_scraped (usps, geoid, payload)"
            """ VALUES ('AL', '0177256', '{"youtube_channel_checks": [{"outcome": "not_found"}]}')"""
        )
    disposable_conn.commit()

    al = next(r for r in pipeline_stage_report(disposable_conn)["rows"] if r["stage"] == "discover")
    assert al["searched_none"] == 1  # only the special district the fixture stamps (#4557)
    out = dm.discover_misses(disposable_conn, limit=50)
    assert out["status_counts"]["never_searched"] == al["not_searched"] == out["total"] - 1


@pytest.mark.db
def test_open_publica_and_hand_saved_videos_count_4228(disposable_conn) -> None:
    from api.batch_jobs.held_places import held_places_sql

    with disposable_conn.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS gold")
        cur.execute("CREATE TABLE gold.openpublica_jurisdiction_crosswalk (government_id text, jurisdiction_id text)")
        cur.execute("CREATE TABLE bronze.bronze_openpublica_meeting (government_id text)")
        cur.execute("CREATE TABLE bronze.bronze_manual_recording (jurisdiction_id text)")
        cur.execute("INSERT INTO gold.openpublica_jurisdiction_crosswalk VALUES ('g1', 'op_with'), ('g2', 'op_without')")
        cur.execute("INSERT INTO bronze.bronze_openpublica_meeting VALUES ('g1'), ('g1')")
        cur.execute("INSERT INTO bronze.bronze_manual_recording VALUES ('by_hand'), (NULL)")
        cur.execute(held_places_sql(disposable_conn) + " ORDER BY 1")
        assert [r[0] for r in cur.fetchall()] == ["by_hand", "county_01073", "op_with"]


@pytest.mark.db
def test_recent_only_needs_meetings_on_two_dates_in_one_source_5079(disposable_conn) -> None:
    from api.batch_jobs.held_places import held_places_sql

    with disposable_conn.cursor() as cur:
        cur.execute("ALTER TABLE bronze.bronze_event_youtube ADD COLUMN IF NOT EXISTS title text")
        cur.execute("ALTER TABLE bronze.bronze_event_youtube ADD COLUMN IF NOT EXISTS published_at timestamptz")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS intermediate.int_recorded_meeting (jurisdiction_id text, meeting_date date)"
        )
        for jid, title, days in (
            ("two_dates", "City Council Meeting", 3),
            ("two_dates", "Planning Commission", 10),
            ("not_meetings", "Holiday Parade", 3),
            ("not_meetings", "Tree Lighting", 10),
            ("too_old", "City Council Meeting", 3),
            ("too_old", "City Council Meeting", 90),
            ("one_meeting_two_sources", "City Council Meeting", 3),
        ):
            cur.execute(
                "INSERT INTO bronze.bronze_event_youtube (video_id, jurisdiction_id, title, published_at)"
                " VALUES (%s, %s, %s, now() - make_interval(days => %s))",
                (f"{jid}_{days}", jid, title, days),
            )
        cur.execute("INSERT INTO intermediate.int_recorded_meeting VALUES ('one_meeting_two_sources', CURRENT_DATE - 4)")
        cur.execute(held_places_sql(disposable_conn, recent_only=True))
        assert [r[0] for r in cur.fetchall()] == ["two_dates"]
