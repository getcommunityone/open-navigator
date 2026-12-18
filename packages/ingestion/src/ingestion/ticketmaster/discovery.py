"""Read Ticketmaster shows at public venues a government runs (#4556).

    python -m ingestion.ticketmaster.discovery venues --state AL [--city Tuscaloosa | --venue-id ID] [--dry-run]
    python -m ingestion.ticketmaster.discovery candidates --state AL [--city Tuscaloosa]
    # a person checks each candidate and adds the right ones to public_venue_ticketmaster_seed.csv, then:
    python -m hosting.dbt_guard -- build --select public_venue_ticketmaster_seed public_venue_ticketmaster
    python -m ingestion.ticketmaster.discovery events --state AL [--city Tuscaloosa] [--dry-run]
    python -m hosting.dbt_guard -- build --select stg_ticketmaster_venue stg_ticketmaster_event ticketmaster_event \\
        local_event

``venues`` searches the API for public venues by name (one call per venue, skipping those searched in the last 30
days): every venue with a known operator in a government's city or town, or one venue by ``--venue-id``.
``candidates`` prints what the search found beside our venue, for review; nothing is matched by name alone.
``events`` asks for the events of each reviewed venue only, so events at businesses are never requested.
To take an event down at its owner's request (Ticketmaster's terms: within 24 hours), then rebuild local_event:

    python -m ingestion.ticketmaster.discovery remove EVENT_ID --reason "asked by the organizer"

Needs TICKETMASTER_API_KEY (not for candidates or remove). One request a second at most; a 401, 403 or 429 stops the
run.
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

# Public venues to search for: those with a known operator (curated, or on the city's own facility pages) in a city
# or town that is a government, or the one --venue-id names; in the state (and town); not searched lately.
VENUES_TO_SEARCH_SQL = f"""
SELECT v.venue_id, v.venue_name
FROM gold.public_venue v
JOIN gold.jurisdictions j ON j.jurisdiction_id = v.jurisdiction_id
LEFT JOIN {bronze.SEARCH_TABLE} s ON s.venue_id = v.venue_id
WHERE v.state_code = %(state)s
  AND (
      (%(venue_id)s::text IS NULL AND v.operator IS NOT NULL AND j.is_government
       AND j.jurisdiction_type IN ('city', 'town'))
      OR v.venue_id = %(venue_id)s
  )
  AND (%(city)s::text IS NULL OR lower(j.name) = lower(%(city)s))
  AND (%(venue_id)s::text IS NOT NULL OR s.searched_at IS NULL
       OR s.searched_at < now() - interval '{RESEARCH_DAYS} days')
ORDER BY v.meeting_count DESC NULLS LAST, v.venue_id
"""
# What the venue search found, beside our venue, for a person to review.
CANDIDATES_SQL = f"""
SELECT v.venue_id, v.venue_name, v.operator, v.address, j.name,
       c.ticketmaster_venue_id, c.name, c.address, c.city,
       EXISTS (SELECT 1 FROM gold.public_venue_ticketmaster m
               WHERE m.ticketmaster_venue_id = c.ticketmaster_venue_id) AS reviewed
FROM {bronze.VENUE_TABLE} c
JOIN gold.public_venue v ON v.venue_id = c.venue_id
JOIN gold.jurisdictions j ON j.jurisdiction_id = v.jurisdiction_id
WHERE v.state_code = %(state)s AND (%(city)s::text IS NULL OR lower(j.name) = lower(%(city)s))
ORDER BY v.venue_id, c.name
"""
# Ticketmaster venues a person matched to a public venue (public_venue_ticketmaster_seed).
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
    venue_id: str | None = None,
) -> int:
    cur.execute(
        VENUES_TO_SEARCH_SQL, {"state": state, "city": city, "venue_id": venue_id}
    )
    targets = cur.fetchall()[:limit]
    logger.info("{} public venues to search for", len(targets))
    found = 0
    for our_id, name in targets:
        now = datetime.now(UTC)
        venues = [v for v in (parse_venue(o) for o in client.venues(name, state)) if v]
        found += len(venues)
        logger.info("{}: {} Ticketmaster venues named like it", our_id, len(venues))
        if dry_run:
            continue
        for row in bronze.venue_rows(our_id, venues, now):
            cur.execute(bronze.VENUE_UPSERT, row)
        cur.execute(bronze.SEARCH_UPSERT, (our_id, name, state, len(venues), now))
        cur.connection.commit()
    return found


def list_candidates(cur, *, state: str, city: str | None) -> int:
    cur.execute(CANDIDATES_SQL, {"state": state, "city": city})
    rows = cur.fetchall()
    for (
        v_id,
        v_name,
        operator,
        v_addr,
        place,
        tm_id,
        tm_name,
        tm_addr,
        tm_city,
        reviewed,
    ) in rows:
        logger.info(
            "{} {} | ours: {} ({}, run by {}, {}) | Ticketmaster: {} {} ({}, {})",
            "REVIEWED" if reviewed else "check   ",
            v_id,
            v_name,
            place,
            operator or "unknown",
            v_addr or "no address",
            tm_id,
            tm_name,
            tm_addr or "no address",
            tm_city or "no city",
        )
    logger.info(
        "{} candidates. Add a row to public_venue_ticketmaster_seed.csv only when a government runs the venue and the "
        "addresses are the same building.",
        len(rows),
    )
    return len(rows)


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
    parser.add_argument("step", choices=["venues", "candidates", "events", "remove"])
    parser.add_argument(
        "event_id", nargs="?", help="for remove: the Ticketmaster event id"
    )
    parser.add_argument("--state", help="two-letter state code, e.g. AL")
    parser.add_argument("--city", help="only public venues in this city or town")
    parser.add_argument(
        "--venue-id", help="venues: search this one public venue (any operator)"
    )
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
    if args.step in ("venues", "events"):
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
        if args.step == "candidates":
            list_candidates(cur, state=state, city=args.city)
            conn.rollback()
            return 0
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
                        venue_id=args.venue_id,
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
