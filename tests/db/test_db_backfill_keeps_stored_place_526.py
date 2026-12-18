"""#526: refilling a channel from the YouTube API keeps the place a video is already filed under.

Runs ``scrapers.youtube.backfill_channel_from_api.upsert_rows``' real ON CONFLICT on a fresh database inside the
throwaway cluster (``backfill_keeps_place_test``; the shared seed database is not touched), with only the columns the
upsert writes. Every row is synthetic.
"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

import psycopg2
import pytest
from scrapers.youtube import backfill_channel_from_api as bf

pytestmark = pytest.mark.db

DB_NAME = "backfill_keeps_place_test"

SCHEMA = """
CREATE SCHEMA bronze;
CREATE TABLE bronze.bronze_event_youtube (
    video_id text PRIMARY KEY, title text, description text, published_at timestamp, event_date date,
    jurisdiction_id text, jurisdiction_name text, jurisdiction_type text, city text, state_code text, state text,
    channel_id text, channel_url text, channel_type text, video_url text, duration_minutes integer,
    datasource text, datasource_id text, loaded_at timestamp, last_updated timestamp
);
"""


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


@pytest.fixture()
def conn(seeded_db):
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as c:
        c.execute(f"DROP DATABASE IF EXISTS {DB_NAME}")
        c.execute(f"CREATE DATABASE {DB_NAME}")
    admin.close()
    conn = psycopg2.connect(_dsn_for(seeded_db, DB_NAME))
    with conn, conn.cursor() as c:
        c.execute(SCHEMA)
    yield conn
    conn.close()


def _refill(conn, video_id: str, title: str, jid: str, name: str) -> None:
    bf.upsert_rows(
        conn,
        [{"video_id": video_id, "title": title, "published_at": "2021-02-22T18:00:00Z"}],
        jurisdiction_id=jid,
        jurisdiction_name=name,
        jurisdiction_type="municipality",
        state_code="AL",
        state="Alabama",
        city=name,
        channel_id="UC_shared",
        channel_type="municipal",
    )


def _place(conn, video_id: str) -> tuple[str, str, str]:
    with conn.cursor() as c:
        c.execute("SELECT jurisdiction_id, jurisdiction_name, city FROM bronze.bronze_event_youtube WHERE video_id = %s",
                  (video_id,))
        return c.fetchone()


def test_neutral_title_keeps_the_first_place(conn):
    _refill(conn, "parade", "Christmas Parade 12/11/2020", "bear_creek_0104852", "Bear Creek")
    _refill(conn, "parade", "Christmas Parade 12/11/2020", "marion_0146768", "Marion")
    assert _place(conn, "parade") == ("bear_creek_0104852", "Bear Creek", "Bear Creek")


def test_title_naming_the_refilled_place_moves_it_and_stays(conn):
    _refill(conn, "ham", "Hamilton City Council Meeting 02/22/2021", "winfield_0182992", "Winfield")
    _refill(conn, "ham", "Hamilton City Council Meeting 02/22/2021", "hamilton_0132848", "Hamilton")
    assert _place(conn, "ham")[0] == "hamilton_0132848"
    _refill(conn, "ham", "Hamilton City Council Meeting 02/22/2021", "winfield_0182992", "Winfield")
    assert _place(conn, "ham")[0] == "hamilton_0132848"


def test_same_geoid_and_placeholder_ids_take_the_refill(conn):
    _refill(conn, "ids", "Some video", "municipality_0182992", "Winfield")
    _refill(conn, "ids", "Some video", "winfield_0182992", "Winfield")
    assert _place(conn, "ids")[0] == "winfield_0182992"
    _refill(conn, "ph", "Some video", "c-AL-01125", "Tuscaloosa")
    _refill(conn, "ph", "Some video", "tuscaloosa_0177256", "Tuscaloosa")
    assert _place(conn, "ph")[0] == "tuscaloosa_0177256"
