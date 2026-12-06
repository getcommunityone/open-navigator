"""#627: with --include-untyped-meetings (on for --newest), videos typed OTHER or UNKNOWN whose title names a meeting
are analyzed; untyped sports or PR videos still are not.

Runs ``fetch_videos``' own SQL on a fresh database inside the throwaway cluster (``fetch_videos_test``; the shared seed
database is not touched), with only the columns the query reads. Every row is synthetic.
"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

import psycopg2
import pytest
from llm.gemini import browser_policy_analysis as bpa

pytestmark = pytest.mark.db

DB_NAME = "fetch_videos_test"
JID = "tuscaloosa_0177256"

SCHEMA = """
CREATE SCHEMA bronze;
CREATE TABLE event_youtube_with_jurisdiction (
    video_id text, video_url text, title text, last_updated timestamp, event_date date, audio_file_path text,
    jurisdiction_id text, channel_id text, duration_minutes integer, published_at timestamp,
    jurisdiction_name text, jurisdiction_type text, state_code text, state text, meeting_type text, datasource text
);
CREATE TABLE bronze.bronze_event_youtube_transcript (video_id text, has_transcript boolean, transcript_source text);
CREATE TABLE bronze.bronze_youtube_channel_classification (channel_id text, is_junk boolean);
"""

# (video_id, meeting_type, title, channel_id). One government channel and one channel classified as junk.
VIDEOS = [
    ("v_council", "CITY_COUNCIL", "City Council Regular Meeting", "UC_gov"),
    ("v_finance", "OTHER", "Finance Committee Meeting", "UC_gov"),
    ("v_precouncil", "UNKNOWN", "Pre-Council Briefing", "UC_gov"),
    ("v_hearing", "", "Public Hearing on the Budget", "UC_gov"),
    ("v_football", "OTHER", "Varsity Football Highlights", "UC_gov"),
    ("v_parade", "UNKNOWN", "Holiday Parade Livestream", "UC_gov"),
    ("v_junk", "OTHER", "Board Meeting Prank", "UC_junk"),
]


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


@pytest.fixture()
def videos_db(seeded_db, monkeypatch):
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f"DROP DATABASE IF EXISTS {DB_NAME}")
        cur.execute(f"CREATE DATABASE {DB_NAME}")
    dsn = _dsn_for(seeded_db, DB_NAME)
    conn = psycopg2.connect(dsn)
    with conn, conn.cursor() as cur:
        cur.execute(SCHEMA)
        for i, (vid, mtype, title, channel) in enumerate(VIDEOS):
            cur.execute(
                "INSERT INTO event_youtube_with_jurisdiction (video_id, video_url, title, last_updated, event_date, "
                "jurisdiction_id, channel_id, duration_minutes, jurisdiction_name, state_code, state, meeting_type, "
                "datasource) VALUES (%s, %s, %s, now() - %s * interval '1 day', date '2026-11-17' - %s, %s, %s, 60, "
                "'Tuscaloosa', 'AL', 'Alabama', %s, 'youtube')",
                (vid, f"https://www.youtube.com/watch?v={vid}", title, i, i, JID, channel, mtype),
            )
            cur.execute(
                "INSERT INTO bronze.bronze_event_youtube_transcript VALUES (%s, true, 'youtube_captions')", (vid,)
            )
        cur.execute("INSERT INTO bronze.bronze_youtube_channel_classification VALUES ('UC_junk', true)")
    conn.close()
    monkeypatch.setenv("API_DB_SCHEMA", "public")
    try:
        yield dsn
    finally:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)")
        admin.close()


def _ids(dsn: str, **kwargs) -> set[str]:
    rows = bpa.fetch_videos(dsn, JID, dedupe_duplicate_meetings=False, **kwargs)
    return {r.video_id for r in rows}


def test_by_default_untyped_videos_stay_out(videos_db):
    """The quota guard is unchanged without the flag: only typed meetings are selected."""
    assert _ids(videos_db) == {"v_council"}


def test_with_the_flag_untyped_videos_with_meeting_titles_come_in(videos_db):
    assert _ids(videos_db, include_untyped_meetings=True) == {"v_council", "v_finance", "v_precouncil", "v_hearing"}


def test_untyped_sports_and_events_and_junk_channels_stay_out(videos_db):
    got = _ids(videos_db, include_untyped_meetings=True)
    assert not got & {"v_football", "v_parade"}
    assert "v_junk" not in got  # a junk channel stays out even when the title says "Board Meeting"
