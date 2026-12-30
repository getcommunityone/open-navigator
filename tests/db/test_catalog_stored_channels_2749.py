"""#2749: the per-place catalog falls back to a place's stored channels, and `auto` unions its sources.

Runs ``scrapers.youtube.catalog_channels``' SQL on a fresh database inside the throwaway cluster
(``catalog_channels_test``; the shared seed database is not touched), with only the columns the queries read. Every
row is synthetic.
"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

import psycopg2
import pytest
from psycopg2.extras import RealDictCursor
from scrapers.youtube import catalog_channels as cc

pytestmark = pytest.mark.db

DB_NAME = "catalog_channels_test"

SCHEMA = """
CREATE SCHEMA bronze;
CREATE SCHEMA intermediate;
CREATE TABLE bronze.bronze_event_youtube (
    video_id text, channel_id text, channel_url text, jurisdiction_id text, jurisdiction_name text,
    state_code text, state text, jurisdiction_type text
);
CREATE TABLE bronze.bronze_youtube_channel_classification (channel_id text, is_junk boolean, is_government boolean);
CREATE TABLE bronze.bronze_jurisdictions_municipalities_scraped (
    jurisdiction_id text, youtube_channel_url text, youtube_channel_selection_method text
);
CREATE TABLE intermediate.int_jurisdictions (jurisdiction_id text, name text, jurisdiction_type text);
CREATE TABLE intermediate.int_events_channels (jurisdiction_id text, youtube_channel_id text);
CREATE TABLE intermediate.int_events_channels_registry (
    channel_id text, channel_url text, channel_title text, jurisdiction_id text, state_code text, state text,
    flagged_as_junk boolean
);
"""

# (video_id, channel_id, jurisdiction_id, name)
VIDEOS = [
    # Tuscaloosa: its channel is only on stored videos (one under a legacy id form).
    ("v1", "UC_tus", "tuscaloosa_0177256", "Tuscaloosa"),
    ("v2", "UC_tus", "municipality_0177256", "Tuscaloosa"),
    # Northport: a government channel, plus a junk channel the classifier gated.
    ("v3", "UC_nor", "northport_0155200", "Northport"),
    ("v4", "UC_junk", "northport_0155200", "Northport"),
    # A channel stored under two places is left out for both.
    ("v5", "UC_shared", "northport_0155200", "Northport"),
    ("v6", "UC_shared", "cottondale_0117800", "Cottondale"),
]


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


@pytest.fixture()
def cur(seeded_db):
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {DB_NAME}")
        c.execute(f"CREATE DATABASE {DB_NAME}")
    conn = psycopg2.connect(_dsn_for(seeded_db, DB_NAME))
    with conn, conn.cursor() as c:
        c.execute(SCHEMA)
        for vid, ch, jid, name in VIDEOS:
            c.execute(
                "INSERT INTO bronze.bronze_event_youtube VALUES (%s, %s, %s, %s, %s, 'AL', 'Alabama', 'municipality')",
                (vid, ch, f"https://www.youtube.com/channel/{ch}", jid, name),
            )
        c.execute("INSERT INTO bronze.bronze_youtube_channel_classification VALUES ('UC_junk', true, false)")
        c.execute(
            "INSERT INTO intermediate.int_jurisdictions VALUES "
            "('tuscaloosa_0177256', 'Tuscaloosa', 'municipality'), ('northport_0155200', 'Northport', 'municipality'),"
            "('cottondale_0117800', 'Cottondale', 'municipality'), ('arlington_0102956', 'Arlington', 'municipality'),"
            "('hoover_0135896', 'Hoover', 'municipality')"
        )
        # Hoover: only in the registry. Arlington: nowhere.
        c.execute(
            "INSERT INTO intermediate.int_events_channels_registry VALUES "
            "('UC_hoo', 'https://www.youtube.com/channel/UC_hoo', 'City of Hoover', 'hoover_0135896', 'AL', 'Alabama', false),"
            "('UC_flag', null, 'Prank TV', 'hoover_0135896', 'AL', 'Alabama', true)"
        )
        c.execute("INSERT INTO intermediate.int_events_channels VALUES ('northport_0155200', 'UC_nor')")
    with conn.cursor(cursor_factory=RealDictCursor) as c:
        yield c
    conn.close()


def _channel_ids(row):
    return sorted(ch["channel_id"] for ch in row["youtube_channels"])


def test_place_with_a_channel_only_on_stored_videos_is_found(cur):
    rows = cc.stored_channel_rows(cur, ["AL"], "tuscaloosa_0177256")
    assert len(rows) == 1 and rows[0]["jurisdiction_id"] == "tuscaloosa_0177256"
    assert _channel_ids(rows[0]) == ["UC_tus"]


def test_gated_and_shared_channels_are_left_out(cur):
    rows = cc.stored_channel_rows(cur, None, "northport_0155200")
    assert _channel_ids(rows[0]) == ["UC_nor"]
    assert cc.stored_channel_rows(cur, None, "cottondale_0117800") == []


def test_bulk_stored_lists_known_places_once(cur):
    rows = {r["jurisdiction_id"]: _channel_ids(r) for r in cc.stored_channel_rows(cur, ["AL"])}
    assert rows == {"tuscaloosa_0177256": ["UC_tus"], "northport_0155200": ["UC_nor"]}


def test_auto_unions_verified_registry_and_stored(cur):
    verified = [{"jurisdiction_id": "northport_0155200", "jurisdiction_name": "Northport", "state_code": "AL",
                 "youtube_channels": [{"channel_id": "UC_nor", "channel_url": "u", "channel_title": "Northport"}]}]
    merged = cc.merge_channel_rows(
        verified, cc.registry_channel_rows(cur, ["AL"]), cc.stored_channel_rows(cur, ["AL"])
    )
    by_place = {r["jurisdiction_id"]: _channel_ids(r) for r in merged}
    assert by_place == {
        "northport_0155200": ["UC_nor"],
        "hoover_0135896": ["UC_hoo"],
        "tuscaloosa_0177256": ["UC_tus"],
    }


def test_places_with_no_channel_from_any_source(cur):
    ids = ["tuscaloosa_0177256", "northport_0155200", "hoover_0135896", "cottondale_0117800", "arlington_0102956"]
    assert cc.places_with_any_channel(cur, ids) == {"tuscaloosa_0177256", "northport_0155200", "hoover_0135896"}


def test_missing_relations_read_as_empty(cur):
    cur.execute("DROP TABLE bronze.bronze_youtube_channel_classification, intermediate.int_events_channels_registry")
    assert cc.registry_channel_rows(cur) == []
    # Without the classification table, the junk channel is no longer gated.
    assert _channel_ids(cc.stored_channel_rows(cur, None, "northport_0155200")[0]) == ["UC_junk", "UC_nor"]


def test_a_cataloged_channel_no_other_source_sees_is_listed_for_its_one_place(cur):
    """#5659: Discover found these channels, and neither the registry nor the stored videos list them."""
    cur.execute(
        "CREATE TABLE bronze.bronze_events_channels (channel_id text, channel_url text, channel_title text,"
        " discovery_method text, flagged_as_junk boolean, jurisdictions jsonb)"
    )
    arlington = '[{"jurisdiction_id": "arlington_0102956", "jurisdiction_name": "Arlington", "state_code": "AL"}]'
    two = arlington[:-1] + ', {"jurisdiction_id": "hoover_0135896", "state_code": "AL"}]'
    water = (
        '[{"jurisdiction_id": "special_district_01", "jurisdiction_name": "Test Water District",'
        ' "state_code": "AL"}]'
    )
    cur.executemany(
        "INSERT INTO bronze.bronze_events_channels VALUES (%s, NULL, 'Home', %s, %s, %s)",
        [
            ("UC_arl", "website_scrape", False, arlington),
            ("UC_guess", "pattern_match", False, arlington),
            ("UC_flagged", "website_scrape", True, arlington),
            ("UC_junk", "website_scrape", False, arlington),  # gated by the classifier
            ("UC_two", "website_scrape", False, two),
            ("UC_tus", "website_scrape", False, arlington),  # stored videos already say Tuscaloosa
            ("UC_none", "website_scrape", False, None),
            ("UC_water", "website_scrape", False, water),  # special districts aren't in int_jurisdictions
            ("UC_fire", "website_scrape", False, water),  # ... so its stored video doesn't list it either
        ],
    )
    cur.execute(
        "INSERT INTO bronze.bronze_event_youtube (video_id, channel_id, jurisdiction_id)"
        " VALUES ('fire1', 'UC_fire', 'special_district_01')"
    )
    rows = cc.catalog_only_channel_rows(cur, ["AL"])
    assert [(r["jurisdiction_id"], r["jurisdiction_type"], _channel_ids(r)) for r in rows] == [
        ("arlington_0102956", "municipality", ["UC_arl"]),
        ("special_district_01", "special_district", ["UC_fire", "UC_water"]),
    ]
    assert rows[1]["jurisdiction_name"] == "Test Water District"
    assert cc.catalog_only_channel_rows(cur, ["GA"]) == []


def test_no_catalog_table_means_no_catalog_channels(cur):
    assert cc.catalog_only_channel_rows(cur) == []
