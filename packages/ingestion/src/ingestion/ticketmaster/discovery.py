"""Read Ticketmaster shows at our public venues (#4556).

Two steps, with a dbt build between them:

    python -m ingestion.ticketmaster.discovery venues --state AL [--city Tuscaloosa] [--dry-run]
    dbt build --select stg_ticketmaster_venue public_venue_ticketmaster
    python -m ingestion.ticketmaster.discovery events --state AL [--city Tuscaloosa] [--dry-run]
    dbt build --select stg_ticketmaster_event ticketmaster_event local_event

``venues`` searches the API for each public venue by name (one call per venue, skipping those searched in the last 30
days). ``events`` asks for the events of each matched venue only, so events at private venues are never requested.
To take an event down at its owner's request (Ticketmaster's terms: within 24 hours), then rebuild local_event:

    python -m ingestion.ticketmaster.discovery remove EVENT_ID --reason "asked by the organizer"

Needs TICKETMASTER_API_KEY. One request a second at most; a 401, 403 or 429 stops the run.
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from datetime import UTC, datetime

from loguru import logger

from ingestion.ticketmaster import bronze
from ingestion.ticketmaster.client import DiscoveryClient, TicketmasterError, api_key
from ingestion.ticketmaster.parse import parse_event, parse_venue

RESEARCH_DAYS = 30

# Public venues to search for: only those a name-and-place match may use (a city or town venue with a known operator,
# i.e. curated or on the city's own facility pages), in the state (and town), not searched lately. A venue named only in
# meetings could be a business, so it is matched by a person in public_venue_ticketmaster_seed, never by search.
VENUES_TO_SEARCH_SQL = f"""
SELECT v.venue_id, v.venue_name
FROM gold.public_venue v
JOIN gold.jurisdictions j ON j.jurisdiction_id = v.jurisdiction_id
LEFT JOIN {bronze.SEARCH_TABLE} s ON s.venue_id = v.venue_id
WHERE v.state_code = %(state)s
  AND v.operator IS NOT NULL
  AND j.jurisdiction_type IN ('city', 'town')
  AND (%(city)s::text IS NULL OR lower(j.name) = lower(%(city)s))
  AND (s.searched_at IS NULL OR s.searched_at < now() - interval '{RESEARCH_DAYS} days')
ORDER BY v.meeting_count DESC NULLS LAST, v.venue_id
"""
# Ticketmaster venues dbt matched to a public venue.
MATCHED_SQL = """
SELECT DISTINCT m.ticketmaster_venue_id
FROM gold.public_venue_ticketmaster m
JOIN gold.public_venue v ON v.venue_id = m.venue_id
JOIN gold.jurisdictions j ON j.jurisdiction_id = v.jurisdiction_id
WHERE v.state_code = %(state)s AND (%(city)s::text IS NULL OR lower(j.name) = lower(%(city)s))
ORDER BY 1
"""


def search_venues(
    client: DiscoveryClient,
    cur,
    *,
    state: str,
    city: str | None,
    dry_run: bool,
    limit: int,
) -> int:
    cur.execute(VENUES_TO_SEARCH_SQL, {"state": state, "city": city})
    targets = cur.fetchall()[:limit]
    logger.info("{} public venues to search for", len(targets))
    found = 0
    for venue_id, name in targets:
        now = datetime.now(UTC)
        venues = [v for v in (parse_venue(o) for o in client.venues(name, state)) if v]
        found += len(venues)
        logger.info("{}: {} Ticketmaster venues named like it", venue_id, len(venues))
        if dry_run:
            continue
        for row in bronze.venue_rows(venue_id, venues, now):
            cur.execute(bronze.VENUE_UPSERT, row)
        cur.execute(bronze.SEARCH_UPSERT, (venue_id, name, state, len(venues), now))
        cur.connection.commit()
    return found


def read_events(
    client: DiscoveryClient, cur, *, state: str, city: str | None, dry_run: bool
) -> int:
    cur.execute(MATCHED_SQL, {"state": state, "city": city})
    venue_ids = [r[0] for r in cur.fetchall()]
    logger.info("{} Ticketmaster venues matched to public venues", len(venue_ids))
    total = 0
    for tm_venue_id in venue_ids:
        now = datetime.now(UTC)
        # Each event is stored under the venue we asked about, so it lines up with that venue's read below.
        events = [
            dataclasses.replace(e, ticketmaster_venue_id=tm_venue_id)
            for e in (parse_event(o) for o in client.venue_events(tm_venue_id))
            if e
        ]
        total += len(events)
        logger.info("{}: {} events", tm_venue_id, len(events))
        if dry_run:
            continue
        for row in bronze.event_rows(events, now):
            cur.execute(bronze.EVENT_UPSERT, row)
        cur.execute(bronze.VENUE_READ_UPSERT, (tm_venue_id, len(events), now))
        cur.connection.commit()
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=["venues", "events", "remove"])
    parser.add_argument(
        "event_id", nargs="?", help="for remove: the Ticketmaster event id"
    )
    parser.add_argument("--state", help="two-letter state code, e.g. AL")
    parser.add_argument("--city", help="only public venues in this city or town")
    parser.add_argument(
        "--limit",
        type=int,
        default=500,
        help="venues: at most this many searches (default 500)",
    )
    parser.add_argument("--reason", default="asked by its owner", help="remove: why")
    parser.add_argument(
        "--dry-run", action="store_true", help="call the API, write nothing"
    )
    parser.add_argument(
        "--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)"
    )
    args = parser.parse_args(argv)
    if args.step == "remove" and not args.event_id:
        parser.error("remove needs an event id")
    if args.step != "remove" and (not args.state or len(args.state) != 2):
        parser.error("--state needs a two-letter code")

    from core_lib.redact import install_log_redaction
    from dotenv import load_dotenv

    load_dotenv()
    install_log_redaction()
    key = None
    if args.step != "remove":
        try:
            key = api_key()
        except RuntimeError as exc:
            logger.error("{}", exc)
            return 2
    import psycopg2

    try:
        dsn = bronze.local_dsn(args.dsn)
    except RuntimeError as exc:
        logger.error("{}", exc)
        return 2
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(bronze.CREATE_SQL)
        if not args.dry_run:
            conn.commit()
        if args.step == "remove":
            if args.dry_run:
                conn.rollback()
                logger.info("Dry run: {} would be taken down.", args.event_id)
                return 0
            cur.execute(
                bronze.REMOVE_SQL, (args.event_id, args.reason, datetime.now(UTC))
            )
            conn.commit()
            logger.success(
                "{} is taken down and won't be stored again; rebuild ticketmaster_event and local_event.",
                args.event_id,
            )
            return 0
        state = args.state.upper()
        with DiscoveryClient(key) as client:
            try:
                if args.step == "venues":
                    n = search_venues(
                        client,
                        cur,
                        state=state,
                        city=args.city,
                        dry_run=args.dry_run,
                        limit=args.limit,
                    )
                    logger.success(
                        "{} candidate venues from {} requests", n, client.requests
                    )
                else:
                    n = read_events(
                        client, cur, state=state, city=args.city, dry_run=args.dry_run
                    )
                    logger.success("{} events from {} requests", n, client.requests)
            except TicketmasterError as exc:
                logger.error("{} after {} requests; stopping.", exc, client.requests)
                return 1
            finally:
                if args.dry_run:
                    conn.rollback()
    return 0


if __name__ == "__main__":
    sys.exit(main())
