"""Warehouse access for organization events (#1347): the local warehouse only, never Neon."""

from __future__ import annotations

import os

WEBSITE_TABLE = "bronze.bronze_organization_website"
EVENT_TABLE = "bronze.bronze_organization_event"

DDL = f"""
create table if not exists {WEBSITE_TABLE} (
    ein             text primary key,
    website_url     text,
    source_url      text,
    tax_year        integer,
    fetched_at      timestamptz not null default now(),
    crawl_status    text,
    crawled_at      timestamptz,
    events_found    integer
);
create table if not exists {EVENT_TABLE} (
    event_key        text primary key,
    ein              text not null,
    title            text not null,
    start_at         timestamptz,
    start_date       date not null,
    end_at           timestamptz,
    location         text,
    event_url        text,
    source_page_url  text not null,
    source_format    text not null,
    fetched_at       timestamptz not null default now()
);
create index if not exists bronze_organization_event_ein_idx on {EVENT_TABLE} (ein);
-- The start as the event's local wall clock ("7:00 PM"), as the source states it (#1377 review).
alter table {EVENT_TABLE} add column if not exists start_time text;
"""


def dsn(explicit: str | None = None) -> str:
    """``--dsn``, else ``OPEN_NAVIGATOR_DATABASE_URL`` / ``NEON_DATABASE_URL_DEV``. A Neon URL is refused: loads target dev only."""
    url = (
        (explicit or "").strip()
        or (os.environ.get("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
        or (os.environ.get("NEON_DATABASE_URL_DEV") or "").strip()
    )
    if not url:
        raise RuntimeError(
            "No local database URL configured: pass --dsn or set "
            "OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV."
        )
    if "neon.tech" in url:
        raise SystemExit("Refusing to write organization events to Neon; use the local warehouse.")
    return url
