"""Crawl public venues' event calendars into bronze (#3380).

    python -m scrapers.venues.crawl --dry-run
    python -m scrapers.venues.crawl --venue mercedes_benz_amphitheater_tuscaloosa

Read order: schema.org Event JSON-LD on the page, else the ICS feed the page lists, else the listing markup. The
ticket link is stored, never followed.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys
from datetime import UTC, date, datetime

from dotenv import load_dotenv
from loguru import logger

from scrapers.platforms.http import PlatformFetchError
from scrapers.venues import bronze
from scrapers.venues.fetch import VenueFetcher
from scrapers.venues.parse import (
    ParsedEvent,
    find_ics_link,
    parse_ics,
    parse_jsonld_events,
    parse_show_rows,
)
from scrapers.venues.registry import Venue, load_venues


async def read_venue(
    fetcher: VenueFetcher, venue: Venue, fetched_on: date
) -> tuple[list[ParsedEvent], str, str]:
    """(events, read_method actually used, sha256 of the page read). Raises PlatformFetchError on robots or a block."""
    resp = await fetcher.get(venue.calendar_url)
    html = resp.text
    base = str(resp.url)
    sha = hashlib.sha256(resp.content).hexdigest()
    events = parse_jsonld_events(html, base)
    if events:
        return events, "jsonld", sha
    ics = find_ics_link(html, base)
    if ics:
        ics_resp = await fetcher.get(ics)
        events = parse_ics(ics_resp.text, ics)
        if events:
            return events, "ics", hashlib.sha256(ics_resp.content).hexdigest()
    return parse_show_rows(html, base, fetched_on), "page", sha


async def crawl(
    venues: list[Venue],
    *,
    dry_run: bool,
    dsn: str | None,
    fetcher: VenueFetcher | None = None,
) -> int:
    fetched_at = datetime.now(UTC)
    rows: list[dict] = []
    failures = 0
    async with fetcher or VenueFetcher(use_vpn_bypass=True) as f:
        for venue in venues:
            try:
                events, method, sha = await read_venue(f, venue, fetched_at.date())
            except PlatformFetchError as exc:
                logger.error("{}: stopped ({}): {}", venue.venue_id, exc.status, exc)
                failures += 1
                continue
            logger.info("{}: {} events read by {}", venue.venue_id, len(events), method)
            for e in events:
                logger.info(
                    "  {} {} {} (inferred={}) tickets={}",
                    e.event_date,
                    e.gates_text or "",
                    e.title,
                    e.date_inferred,
                    e.ticket_url,
                )
            rows += bronze.rows_for(
                venue.venue_id,
                events,
                sha256=sha,
                listing_url=venue.calendar_url,
                read_method=method,
                fetched_at=fetched_at,
            )
    if dry_run:
        logger.info("dry run: {} rows not written", len(rows))
    elif rows:
        logger.success(
            "loaded {} rows into {}",
            bronze.load(rows, bronze.local_dsn(dsn)),
            bronze.TABLE,
        )
    return failures


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--venue", help="venue_id from the public_venue_seed seed (default: all)"
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="fetch and parse, write nothing"
    )
    ap.add_argument(
        "--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)"
    )
    args = ap.parse_args(argv)
    load_dotenv()
    venues = [v for v in load_venues() if not args.venue or v.venue_id == args.venue]
    if not venues:
        logger.error("no venue matches {}", args.venue)
        return 2
    return 1 if asyncio.run(crawl(venues, dry_run=args.dry_run, dsn=args.dsn)) else 0


if __name__ == "__main__":
    sys.exit(main())
