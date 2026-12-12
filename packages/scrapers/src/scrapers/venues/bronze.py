"""Land parsed venue events in ``bronze.bronze_venue_event`` (#3380), local warehouse only."""

from __future__ import annotations

import os
from datetime import datetime
from urllib.parse import urlsplit

from scrapers.venues.parse import ParsedEvent

TABLE = "bronze.bronze_venue_event"
CREATE_SQL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    venue_id text NOT NULL,
    source_event_key text NOT NULL,
    raw_html_sha256 text NOT NULL,
    title text NOT NULL,
    subtitle text,
    date_text text,
    event_date date,
    date_inferred boolean NOT NULL DEFAULT false,
    gates_text text,
    show_text text,
    gates_time time,
    start_time time,
    ticket_url text,
    source_url text,
    listing_url text NOT NULL,
    read_method text NOT NULL,
    fetched_at timestamptz NOT NULL,
    first_fetched_at timestamptz NOT NULL,
    PRIMARY KEY (venue_id, source_event_key, raw_html_sha256)
);
"""
UPSERT_SQL = f"""
INSERT INTO {TABLE} (venue_id, source_event_key, raw_html_sha256, title, subtitle, date_text, event_date,
    date_inferred, gates_text, show_text, gates_time, start_time, ticket_url, source_url, listing_url,
    read_method, fetched_at, first_fetched_at)
VALUES (%(venue_id)s, %(source_event_key)s, %(raw_html_sha256)s, %(title)s, %(subtitle)s, %(date_text)s,
    %(event_date)s, %(date_inferred)s, %(gates_text)s, %(show_text)s, %(gates_time)s, %(start_time)s,
    %(ticket_url)s, %(source_url)s, %(listing_url)s, %(read_method)s, %(fetched_at)s, %(fetched_at)s)
ON CONFLICT (venue_id, source_event_key, raw_html_sha256) DO UPDATE SET
    fetched_at = EXCLUDED.fetched_at, title = EXCLUDED.title, subtitle = EXCLUDED.subtitle,
    date_text = EXCLUDED.date_text, event_date = EXCLUDED.event_date, date_inferred = EXCLUDED.date_inferred,
    gates_text = EXCLUDED.gates_text, show_text = EXCLUDED.show_text, gates_time = EXCLUDED.gates_time,
    start_time = EXCLUDED.start_time, ticket_url = EXCLUDED.ticket_url, source_url = EXCLUDED.source_url,
    listing_url = EXCLUDED.listing_url, read_method = EXCLUDED.read_method
"""


def local_dsn(explicit: str | None = None) -> str:
    """``--dsn`` or OPEN_NAVIGATOR_DATABASE_URL; only a localhost warehouse is accepted (never Neon or Lakebase)."""
    dsn = (explicit or os.environ.get("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    if not dsn.startswith(("postgresql://", "postgres://")):
        raise RuntimeError(
            "Set OPEN_NAVIGATOR_DATABASE_URL (local Postgres) or pass --dsn."
        )
    if (urlsplit(dsn).hostname or "") not in ("localhost", "127.0.0.1", "::1"):
        raise RuntimeError(
            "Venue events land in the local warehouse only; refusing a non-local database."
        )
    return dsn


def rows_for(
    venue_id: str,
    events: list[ParsedEvent],
    *,
    sha256: str,
    listing_url: str,
    read_method: str,
    fetched_at: datetime,
) -> list[dict]:
    return [
        {
            "venue_id": venue_id,
            "source_event_key": e.source_event_key,
            "raw_html_sha256": sha256,
            "title": e.title,
            "subtitle": e.subtitle,
            "date_text": e.date_text,
            "event_date": e.event_date,
            "date_inferred": e.date_inferred,
            "gates_text": e.gates_text,
            "show_text": e.show_text,
            "gates_time": e.gates_time,
            "start_time": e.start_time,
            "ticket_url": e.ticket_url,
            "source_url": e.source_url or listing_url,
            "listing_url": listing_url,
            "read_method": read_method,
            "fetched_at": fetched_at,
        }
        for e in events
    ]


def load(rows: list[dict], dsn: str) -> int:
    import psycopg2

    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        for r in rows:
            cur.execute(UPSERT_SQL, r)
    return len(rows)
