"""Bronze tables for Ticketmaster (#4556), local warehouse only.

- ``bronze.bronze_ticketmaster_venue``: each venue the API returned when we searched for one of our public venues by
  name (PK ``venue_id``, ``ticketmaster_venue_id``). A person decides which are the same place
  (``public_venue_ticketmaster_seed``).
- ``bronze.bronze_ticketmaster_venue_search``: when each public venue was last searched for, so a run skips recent ones.
- ``bronze.bronze_ticketmaster_event``: one row per event at a matched public venue (PK ``ticketmaster_event_id``).
  ``fetched_at`` is the last run that saw it; dbt serves only events seen in their venue's latest read.
- ``bronze.bronze_ticketmaster_venue_read``: the last read of each Ticketmaster venue and how many events it returned.
- ``bronze.bronze_ticketmaster_removed``: events taken down at their owner's request. The upsert never stores one
  again, and dbt never serves one.

Ticketmaster's terms allow storing event content only "for reasonable periods in order to provide the service". Nothing
clears old rows yet, and a takedown hides an event without erasing its stored copy: both wait on an owner decision (see
``ticketmaster-events.md``).
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable
from datetime import datetime
from urllib.parse import urlsplit

from ingestion.ticketmaster.parse import TicketmasterEvent, TicketmasterVenue

VENUE_TABLE = "bronze.bronze_ticketmaster_venue"
SEARCH_TABLE = "bronze.bronze_ticketmaster_venue_search"
EVENT_TABLE = "bronze.bronze_ticketmaster_event"
REMOVED_TABLE = "bronze.bronze_ticketmaster_removed"
READ_TABLE = "bronze.bronze_ticketmaster_venue_read"

CREATE_SQL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {VENUE_TABLE} (
    venue_id text NOT NULL,
    ticketmaster_venue_id text NOT NULL,
    name text NOT NULL,
    address text,
    city text,
    state_code text,
    postal_code text,
    latitude double precision,
    longitude double precision,
    fetched_at timestamptz NOT NULL,
    first_fetched_at timestamptz NOT NULL,
    PRIMARY KEY (venue_id, ticketmaster_venue_id)
);
CREATE TABLE IF NOT EXISTS {SEARCH_TABLE} (
    venue_id text PRIMARY KEY,
    keyword text NOT NULL,
    state_code text NOT NULL,
    candidates integer NOT NULL,
    searched_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS {EVENT_TABLE} (
    ticketmaster_event_id text PRIMARY KEY,
    name text NOT NULL,
    event_url text,
    local_date date,
    local_time text,
    date_tbd boolean NOT NULL DEFAULT false,
    status_code text,
    ticketmaster_venue_id text,
    classification_segment text,
    raw jsonb NOT NULL,
    venue_read_at timestamptz NOT NULL,
    fetched_at timestamptz NOT NULL,
    first_fetched_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS {READ_TABLE} (
    ticketmaster_venue_id text PRIMARY KEY,
    events integer NOT NULL,
    read_at timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS {REMOVED_TABLE} (
    ticketmaster_event_id text PRIMARY KEY,
    reason text NOT NULL,
    removed_at timestamptz NOT NULL
);
"""

VENUE_UPSERT = f"""
INSERT INTO {VENUE_TABLE} (venue_id, ticketmaster_venue_id, name, address, city, state_code, postal_code, latitude,
    longitude, fetched_at, first_fetched_at)
VALUES (%(venue_id)s, %(ticketmaster_venue_id)s, %(name)s, %(address)s, %(city)s, %(state_code)s, %(postal_code)s,
    %(latitude)s, %(longitude)s, %(fetched_at)s, %(fetched_at)s)
ON CONFLICT (venue_id, ticketmaster_venue_id) DO UPDATE SET
    name = EXCLUDED.name, address = EXCLUDED.address, city = EXCLUDED.city, state_code = EXCLUDED.state_code,
    postal_code = EXCLUDED.postal_code, latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude,
    fetched_at = EXCLUDED.fetched_at
"""
SEARCH_UPSERT = f"""
INSERT INTO {SEARCH_TABLE} (venue_id, keyword, state_code, candidates, searched_at)
VALUES (%s, %s, %s, %s, %s)
ON CONFLICT (venue_id) DO UPDATE SET keyword = EXCLUDED.keyword, state_code = EXCLUDED.state_code,
    candidates = EXCLUDED.candidates, searched_at = EXCLUDED.searched_at
"""
# venue_read_at is the same for every event of one venue read, so dbt can tell which events the latest read returned.
EVENT_UPSERT = f"""
INSERT INTO {EVENT_TABLE} (ticketmaster_event_id, name, event_url, local_date, local_time, date_tbd, status_code,
    ticketmaster_venue_id, classification_segment, raw, venue_read_at, fetched_at, first_fetched_at)
SELECT %(ticketmaster_event_id)s, %(name)s, %(event_url)s, %(local_date)s, %(local_time)s, %(date_tbd)s,
    %(status_code)s, %(ticketmaster_venue_id)s, %(classification_segment)s, %(raw)s::jsonb, %(fetched_at)s,
    %(fetched_at)s, %(fetched_at)s
WHERE NOT EXISTS (SELECT 1 FROM {REMOVED_TABLE} r WHERE r.ticketmaster_event_id = %(ticketmaster_event_id)s)
ON CONFLICT (ticketmaster_event_id) DO UPDATE SET
    name = EXCLUDED.name, event_url = EXCLUDED.event_url, local_date = EXCLUDED.local_date,
    local_time = EXCLUDED.local_time, date_tbd = EXCLUDED.date_tbd, status_code = EXCLUDED.status_code,
    ticketmaster_venue_id = EXCLUDED.ticketmaster_venue_id, classification_segment = EXCLUDED.classification_segment,
    raw = EXCLUDED.raw, venue_read_at = EXCLUDED.venue_read_at, fetched_at = EXCLUDED.fetched_at
"""
# Each venue read is logged, even one that returned nothing, so dbt serves only the events its latest read returned.
VENUE_READ_UPSERT = f"""
INSERT INTO {READ_TABLE} (ticketmaster_venue_id, events, read_at) VALUES (%s, %s, %s)
ON CONFLICT (ticketmaster_venue_id) DO UPDATE SET events = EXCLUDED.events, read_at = EXCLUDED.read_at
"""
REMOVE_SQL = f"""
INSERT INTO {REMOVED_TABLE} (ticketmaster_event_id, reason, removed_at) VALUES (%s, %s, %s)
ON CONFLICT (ticketmaster_event_id) DO UPDATE SET reason = EXCLUDED.reason, removed_at = EXCLUDED.removed_at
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
            "Ticketmaster events land in the local warehouse only; refusing a non-local database."
        )
    return dsn


def venue_rows(
    venue_id: str, venues: Iterable[TicketmasterVenue], fetched_at: datetime
) -> list[dict]:
    return [
        {**v.__dict__, "venue_id": venue_id, "fetched_at": fetched_at} for v in venues
    ]


def event_rows(events: Iterable[TicketmasterEvent], fetched_at: datetime) -> list[dict]:
    return [
        {
            **{k: v for k, v in e.__dict__.items() if k != "raw"},
            "raw": json.dumps(e.raw),
            "fetched_at": fetched_at,
        }
        for e in events
    ]
