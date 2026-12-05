"""Backfill ``bronze.bronze_events_channels`` descriptions and links via YouTube Data API.

Calls ``channels.list`` with ``part=snippet,brandingSettings`` in batches of 50
channel IDs (1 quota unit per batch), storing ``channel_description``,
``channel_external_links`` (preserving any existing About-tab links and adding URLs
found in the description), and ``channel_external_links_fetched_at``.

Uses ``googleapis.com`` only (no youtube.com HTML fetch), so it does not require
the VPN guard.

Example::

    python -m scrapers.youtube.backfill_channel_metadata_from_api --linked
    python -m scrapers.youtube.backfill_channel_metadata_from_api --channel-id UC1zQfSYkxwPLKGk-qDSjlvw
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from typing import Any

import psycopg2
from dotenv import load_dotenv
from loguru import logger

from scrapers.youtube.channel_about_links import (
    _links_from_description_text,
    _merge_link_lists,
    _truncate,
    ensure_bronze_events_channels_link_columns,
)

BATCH_SIZE = 50
_CHANNELS_API_URL = "https://www.googleapis.com/youtube/v3/channels"


def _default_db_url() -> str:
    return (
        os.getenv("DATABASE_URL")
        or os.getenv("NEON_DATABASE_URL_DEV")
        or os.getenv("NEON_DATABASE_URL")
        or "host={h} port={p} dbname=open_navigator user={u} password={pw}".format(
            h=os.getenv("POSTGRES_HOST", "localhost"),
            p=os.getenv("POSTGRES_PORT", "5433"),
            u=os.getenv("POSTGRES_USER", "postgres"),
            pw=os.getenv("POSTGRES_PASSWORD", ""),
        )
    )


def _fetch_channels_batch(api_key: str, channel_ids: Sequence[str]) -> dict[str, Any]:
    params = {
        "part": "snippet,brandingSettings",
        "id": ",".join(channel_ids),
        "key": api_key,
    }
    url = f"{_CHANNELS_API_URL}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)


def parse_channel_api_item(item: dict[str, Any]) -> dict[str, Any]:
    """Extract normalized channel metadata from a YouTube ``channels.list`` item."""
    cid = (item.get("id") or "").strip()
    snippet = item.get("snippet") or {}
    branding_channel = (item.get("brandingSettings") or {}).get("channel") or {}

    title = (snippet.get("title") or branding_channel.get("title") or "").strip() or None
    description = (snippet.get("description") or branding_channel.get("description") or "").strip() or None

    custom_url = (snippet.get("customUrl") or "").strip()
    if custom_url:
        handle = custom_url if custom_url.startswith("@") else f"@{custom_url}"
        channel_url = f"https://www.youtube.com/{handle}"
    else:
        channel_url = f"https://www.youtube.com/channel/{cid}"

    desc_links = _links_from_description_text(description)
    return {
        "channel_id": cid,
        "channel_title": _truncate(title, 500),
        "channel_description": description,
        "channel_url": channel_url,
        "description_links": desc_links,
    }


def fetch_channels_metadata(
    api_key: str,
    channel_ids: Sequence[str],
    *,
    fetcher: Callable[[str, Sequence[str]], dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Fetch channel metadata from YouTube Data API in batches of 50."""
    call = fetcher or _fetch_channels_batch
    clean_ids = [cid.strip() for cid in channel_ids if cid and cid.strip()]
    results: list[dict[str, Any]] = []
    for i in range(0, len(clean_ids), BATCH_SIZE):
        chunk = clean_ids[i : i + BATCH_SIZE]
        data = call(api_key, chunk)
        for item in data.get("items") or []:
            parsed = parse_channel_api_item(item)
            if parsed["channel_id"]:
                results.append(parsed)
    return results


def select_linked_channel_ids(conn, *, only_missing: bool = True, limit: int = 0) -> list[str]:
    """Return distinct ``channel_id``s linked to a jurisdiction in ``bronze_event_youtube``."""
    where_missing = ""
    if only_missing:
        where_missing = """
          AND (
              c.channel_id IS NULL
              OR c.channel_external_links_fetched_at IS NULL
              OR NULLIF(BTRIM(c.channel_description), '') IS NULL
          )
        """
    lim_sql = " LIMIT %s" if limit and limit > 0 else ""
    params: tuple[Any, ...] = (limit,) if limit and limit > 0 else ()
    sql = f"""
        SELECT DISTINCT y.channel_id
        FROM bronze.bronze_event_youtube y
        LEFT JOIN bronze.bronze_events_channels c ON c.channel_id = y.channel_id
        WHERE y.channel_id IS NOT NULL
          AND BTRIM(y.channel_id) != ''
          AND y.jurisdiction_id IS NOT NULL
          {where_missing}
        ORDER BY 1
        {lim_sql}
    """
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return [r[0] for r in cur.fetchall() if r[0]]


def upsert_channels_metadata(conn, rows: Sequence[dict[str, Any]]) -> int:
    """Upsert fetched channel metadata into ``bronze.bronze_events_channels``."""
    if not rows:
        return 0
    ensure_bronze_events_channels_link_columns(conn)
    cids = [r["channel_id"] for r in rows]
    existing_links: dict[str, list[dict[str, str]]] = {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT channel_id, channel_external_links
            FROM bronze.bronze_events_channels
            WHERE channel_id = ANY(%s)
            """,
            (cids,),
        )
        for cid, links in cur.fetchall():
            if isinstance(links, list):
                existing_links[cid] = links

    sql = """
        INSERT INTO bronze.bronze_events_channels (
            channel_id,
            channel_url,
            channel_title,
            channel_description,
            channel_type,
            in_localview,
            in_jurisdictions_details,
            channel_external_links,
            channel_external_links_fetched_at,
            last_updated
        ) VALUES (
            %s, %s, %s, %s, 'unknown',
            FALSE, FALSE,
            %s::jsonb,
            NOW(),
            CURRENT_TIMESTAMP
        )
        ON CONFLICT (channel_id) DO UPDATE SET
            channel_url = CASE
                WHEN NULLIF(BTRIM(bronze.bronze_events_channels.channel_url), '') IS NOT NULL
                THEN bronze.bronze_events_channels.channel_url
                ELSE EXCLUDED.channel_url
            END,
            channel_title = COALESCE(
                NULLIF(BTRIM(EXCLUDED.channel_title), ''),
                bronze.bronze_events_channels.channel_title
            ),
            channel_description = COALESCE(
                NULLIF(BTRIM(EXCLUDED.channel_description), ''),
                bronze.bronze_events_channels.channel_description
            ),
            channel_external_links = EXCLUDED.channel_external_links,
            channel_external_links_fetched_at = EXCLUDED.channel_external_links_fetched_at,
            last_updated = CURRENT_TIMESTAMP
    """
    with conn.cursor() as cur:
        for r in rows:
            cid = r["channel_id"]
            merged = _merge_link_lists(existing_links.get(cid, []), r.get("description_links") or [])
            cur.execute(
                sql,
                (
                    cid,
                    r["channel_url"],
                    r.get("channel_title"),
                    r.get("channel_description"),
                    json.dumps(merged),
                ),
            )
    conn.commit()
    return len(rows)


def main(argv: Sequence[str] | None = None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(description="Backfill channel descriptions & links from YouTube Data API.")
    p.add_argument("--channel-id", action="append", dest="channel_ids", default=[], help="Channel ID (repeatable)")
    p.add_argument("--linked", action="store_true", help="Fetch linked channels missing description or fetched_at")
    p.add_argument("--all-linked", action="store_true", help="Fetch all linked channels regardless of fetched_at")
    p.add_argument("--limit", type=int, default=0, help="Max channels to select from DB (0 = all)")
    p.add_argument("--dry-run", action="store_true", help="Fetch from API and print summary without DB write")
    p.add_argument("--database-url", default=None, help="Postgres connection URL")
    args = p.parse_args(argv)

    api_key = os.environ.get("YOUTUBE_API_KEY")
    if not api_key:
        logger.error("YOUTUBE_API_KEY is required")
        return 2

    db_url = args.database_url or _default_db_url()
    ids: list[str] = [c.strip() for c in (args.channel_ids or []) if c and c.strip()]

    if args.linked or args.all_linked:
        with psycopg2.connect(db_url) as conn:
            db_ids = select_linked_channel_ids(
                conn,
                only_missing=not args.all_linked,
                limit=args.limit,
            )
            ids.extend(db_ids)
            logger.info("Selected {} linked channel(s) from DB", len(db_ids))

    unique_ids = list(dict.fromkeys(ids))
    if not unique_ids:
        logger.error("No channel IDs to fetch (pass --linked, --all-linked, or --channel-id)")
        return 2

    logger.info("Fetching {} channel(s) in {} API batch(es)", len(unique_ids), (len(unique_ids) + BATCH_SIZE - 1) // BATCH_SIZE)
    rows = fetch_channels_metadata(api_key, unique_ids)
    logger.info("API returned {} channel(s)", len(rows))

    if args.dry_run:
        for r in rows[:10]:
            logger.info("dry-run: {} | {} | desc={} chars | links={}", r["channel_id"], r["channel_title"], len(r["channel_description"] or ""), len(r["description_links"]))
        return 0

    with psycopg2.connect(db_url) as conn:
        n = upsert_channels_metadata(conn, rows)
    logger.success("Upserted {} bronze.bronze_events_channels row(s)", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
