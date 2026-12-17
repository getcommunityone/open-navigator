"""City event calendar sites (#4397): the registry, the page reader, bronze and the crawl.

    python -m scrapers.venues.city_calendar --dry-run
    python -m scrapers.venues.city_calendar --calendar liveplay_tuscaloosa
    python -m scrapers.venues.city_calendar --candidates      # cities whose own site links an events calendar

The registry is the dbt seed ``city_event_calendar_seed``; the crawler reads the same CSV. A city's own events page
lists its events as cards. Each card is one event: title, a printed date (or a range), the page the card links to and
a button. A card with no calendar date ("Every Saturday") is skipped, and nothing is filled in that the card does not
print. A ticket link is stored, never followed (same rule as the venue crawl).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import re
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from dotenv import load_dotenv
from loguru import logger

from scrapers.platforms.http import PlatformFetchError
from scrapers.venues.bronze import local_dsn
from scrapers.venues.dates import MONTHS, parse_time
from scrapers.venues.fetch import VenueFetcher, is_ticket_host
from scrapers.venues.registry import ROOT

SEED_PATH = ROOT / "dbt_project" / "seeds" / "city_event_calendar_seed.csv"
READ_METHODS = ("cards",)
TABLE = "bronze.bronze_city_event"


@dataclass(frozen=True)
class CityCalendar:
    city_calendar_id: str
    jurisdiction_id: str
    state_code: str
    state: str
    operator: str
    website_url: str
    calendar_url: str
    read_method: str


def load_calendars(path: Path = SEED_PATH) -> list[CityCalendar]:
    out: list[CityCalendar] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["read_method"] not in READ_METHODS:
                raise ValueError(
                    f"{row['city_calendar_id']}: read_method must be one of {READ_METHODS}"
                )
            out.append(
                CityCalendar(**{f: row[f] for f in CityCalendar.__dataclass_fields__})
            )
    return out


@dataclass
class CityEvent:
    title: str
    date_text: str
    event_date: date
    event_end_date: date | None
    start_time: time | None
    source_url: str  # the event's own page when the card links within the city site, else the listing
    linked_url: str | None  # where the card links (any host)
    ticket_url: str | None  # linked_url when the card's button is a ticket button
    source_event_key: str


_DATE_RE = re.compile(
    r"\b(?P<mon>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(?P<day>\d{1,2})\b(?:\s*,\s*(?P<year>\d{4}))?"
)


def parse_date_range(text: str) -> tuple[date, date | None] | None:
    """First and last calendar date a card prints; None when it prints none ('Every Saturday').

    A date printed without a year takes the year of the next date that has one ('Saturday, April 10 ... and
    Sunday, April 11, 2027'); with no year anywhere the card is not dated. The end is None for a single day.
    """
    found = [(m["mon"], int(m["day"]), m["year"]) for m in _DATE_RE.finditer(text)]
    dates: list[date | None] = []
    for i, (mon, day, year) in enumerate(found):
        y = year or next((int(f[2]) for f in found[i + 1 :] if f[2]), None)
        try:
            dates.append(date(int(y), MONTHS[mon.lower()], day) if y else None)
        except ValueError:
            dates.append(None)
    if not dates or dates[0] is None:
        return None
    last = dates[-1] if dates[-1] and dates[-1] != dates[0] else None
    return dates[0], last


def parse_city_cards(html: str, base_url: str) -> list[CityEvent]:
    """Elementor call-to-action cards on a city events page (LivePlay Tuscaloosa)."""
    base_host = (urlsplit(base_url).hostname or "").removeprefix("www.")
    out: list[CityEvent] = []
    for card in BeautifulSoup(html, "html.parser").select("a.elementor-cta"):
        title_tag = card.select_one(".elementor-cta__title")
        bold = card.select_one(".elementor-cta__description b")
        if not title_tag or not bold:
            continue
        title = " ".join(title_tag.get_text(" ", strip=True).split())
        date_text = " ".join(bold.get_text(" ", strip=True).split())
        span = parse_date_range(date_text)
        if not title or not span:
            continue
        href = urljoin(base_url, card.get("href", "")) if card.get("href") else None
        button = card.select_one(".elementor-cta__button")
        wants_tickets = bool(button and "ticket" in button.get_text(" ").lower())
        own_page = bool(
            href and (urlsplit(href).hostname or "").removeprefix("www.") == base_host
        )
        # Time of day: the clock time after the first date only; a later time on a range is not kept.
        first_clock = _DATE_RE.sub("", date_text, count=1)
        slug = (href or "").rstrip("/").rsplit("/", 1)[-1]
        out.append(
            CityEvent(
                title=title,
                date_text=date_text,
                event_date=span[0],
                event_end_date=span[1],
                start_time=parse_time(first_clock),
                source_url=href if own_page and href else base_url,
                linked_url=href,
                ticket_url=href if wants_tickets else None,
                source_event_key=slug
                or re.sub(r"\W+", "-", f"{title}-{span[0]}".lower()).strip("-"),
            )
        )
    return out


CREATE_SQL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    city_calendar_id text NOT NULL,
    source_event_key text NOT NULL,
    raw_html_sha256 text NOT NULL,
    title text NOT NULL,
    date_text text,
    event_date date,
    event_end_date date,
    start_time time,
    ticket_url text,
    linked_url text,
    source_url text,
    listing_url text NOT NULL,
    read_method text NOT NULL,
    fetched_at timestamptz NOT NULL,
    first_fetched_at timestamptz NOT NULL,
    PRIMARY KEY (city_calendar_id, source_event_key, raw_html_sha256)
);
"""
UPSERT_SQL = f"""
INSERT INTO {TABLE} (city_calendar_id, source_event_key, raw_html_sha256, title, date_text, event_date,
    event_end_date, start_time, ticket_url, linked_url, source_url, listing_url, read_method, fetched_at,
    first_fetched_at)
VALUES (%(city_calendar_id)s, %(source_event_key)s, %(raw_html_sha256)s, %(title)s, %(date_text)s, %(event_date)s,
    %(event_end_date)s, %(start_time)s, %(ticket_url)s, %(linked_url)s, %(source_url)s, %(listing_url)s,
    %(read_method)s, %(fetched_at)s, %(fetched_at)s)
ON CONFLICT (city_calendar_id, source_event_key, raw_html_sha256) DO UPDATE SET
    fetched_at = EXCLUDED.fetched_at, title = EXCLUDED.title, date_text = EXCLUDED.date_text,
    event_date = EXCLUDED.event_date, event_end_date = EXCLUDED.event_end_date, start_time = EXCLUDED.start_time,
    ticket_url = EXCLUDED.ticket_url, linked_url = EXCLUDED.linked_url, source_url = EXCLUDED.source_url
"""


def rows_for(
    cal: CityCalendar, events: list[CityEvent], sha: str, fetched_at: datetime
) -> list[dict]:
    return [
        {
            "city_calendar_id": cal.city_calendar_id,
            "source_event_key": e.source_event_key,
            "raw_html_sha256": sha,
            "title": e.title,
            "date_text": e.date_text,
            "event_date": e.event_date,
            "event_end_date": e.event_end_date,
            "start_time": e.start_time,
            "ticket_url": e.ticket_url,
            "linked_url": e.linked_url,
            "source_url": e.source_url,
            "listing_url": cal.calendar_url,
            "read_method": cal.read_method,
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


async def crawl(
    cals: list[CityCalendar],
    *,
    dry_run: bool,
    dsn: str | None,
    fetcher: VenueFetcher | None = None,
) -> int:
    fetched_at = datetime.now(UTC)
    rows: list[dict] = []
    failures = 0
    async with fetcher or VenueFetcher(use_vpn_bypass=True) as f:
        for cal in cals:
            if is_ticket_host(cal.calendar_url):
                raise ValueError(
                    f"{cal.city_calendar_id}: a ticket seller is not a city calendar"
                )
            try:
                resp = await f.get(cal.calendar_url)
            except PlatformFetchError as exc:
                logger.error(
                    "{}: stopped ({}): {}", cal.city_calendar_id, exc.status, exc
                )
                failures += 1
                continue
            events = parse_city_cards(resp.text, str(resp.url))
            logger.info("{}: {} dated events read", cal.city_calendar_id, len(events))
            for e in events:
                logger.info(
                    "  {} to {} {} tickets={}",
                    e.event_date,
                    e.event_end_date,
                    e.title,
                    e.ticket_url,
                )
            rows += rows_for(
                cal, events, hashlib.sha256(resp.content).hexdigest(), fetched_at
            )
    if dry_run:
        logger.info("dry run: {} rows not written", len(rows))
    elif rows:
        logger.success("loaded {} rows into {}", load(rows, local_dsn(dsn)), TABLE)
    return failures


CANDIDATES_SQL = """
SELECT jurisdiction_id, state_code, platform, website_url, calendar_url, calendar_feed_url
FROM bronze.bronze_venue_city_site
WHERE calendar_url IS NOT NULL
ORDER BY state_code, jurisdiction_id
"""


def candidates(dsn: str) -> list[tuple]:
    """Cities whose own website links an events calendar, for review. Nothing here is crawled."""
    import psycopg2

    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(CANDIDATES_SQL)
        return cur.fetchall()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--calendar", help="city_calendar_id from the seed (default: all)")
    ap.add_argument(
        "--dry-run", action="store_true", help="fetch and parse, write nothing"
    )
    ap.add_argument(
        "--candidates",
        action="store_true",
        help="list city-site calendar links for review",
    )
    ap.add_argument(
        "--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)"
    )
    args = ap.parse_args(argv)
    load_dotenv()
    if args.candidates:
        for row in candidates(local_dsn(args.dsn)):
            print("\t".join(str(x or "") for x in row))
        return 0
    cals = [
        c
        for c in load_calendars()
        if not args.calendar or c.city_calendar_id == args.calendar
    ]
    if not cals:
        logger.error("no calendar matches {}", args.calendar)
        return 2
    return 1 if asyncio.run(crawl(cals, dry_run=args.dry_run, dsn=args.dsn)) else 0


if __name__ == "__main__":
    sys.exit(main())
