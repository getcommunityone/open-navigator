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
import html as html_lib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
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
READ_METHODS = ("cards", "cards+widget")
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
    location_text: str | None = (
        None  # the place the calendar entry prints (widget entries only)
    )
    kept: bool = True
    drop_reason: str | None = (
        None  # why a widget entry was left out of the served calendar
    )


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


# --- The calendar widget (#4426) -------------------------------------------------------------------------------
# The Elementor "Event Calendar" widget embeds its entries as JSON in a data-events attribute of the same page: about
# 700 of them, a Google Calendar export that mixes public events with facility reservations and notices. Every entry
# is read and classified by rules over its own title, description and place; the ones a resident cannot go to are
# kept in bronze with ``kept = false`` and the reason, and never served.

DROP_CLOSURE = "closure_or_cancellation"
DROP_RESERVATION = "reservation_or_rental"
DROP_RELIGIOUS = "religious_service"
DROP_POLITICAL = "political_event"
DROP_BEYOND_HORIZON = "recurrence_beyond_horizon"
DROP_UNCLASSIFIED = "unclassified"
DROP_NO_DATE = "no_date"
HORIZON_DAYS = 366  # a weekly rule the calendar expands for ten more years is not a schedule we can vouch for
REPEAT_MIN = 5  # a title this many times on the calendar is a recurring series

_CLOSURE = re.compile(
    r"\b(closed|closure|cancel+ed|cancel+ation|postponed|weather|delayed|rescheduled|suspended)\b",
    re.IGNORECASE,
)
_RESERVATION = re.compile(
    r"\b(reserved|reservation|rental|rented|private (event|party)|staff only|setup|set-up|tear ?down|maintenance|"
    r"mowing|inspection)\b",
    re.IGNORECASE,
)
# Worship services and religious classes (AGENTS.md, "Nonprofit and neutral"): in the title, or a church as host.
_RELIGIOUS_TITLE = re.compile(
    r"\b(worship|church|baptist|methodist|catholic|prayer|bible|sermon|revival|mosque|synagogue|"
    r"sunday school|devotional|vespers|gospel service)\b",
    re.IGNORECASE,
)
_RELIGIOUS_HOST = re.compile(
    r"hosted by[^.\n]{0,80}\b(church|baptist|methodist|catholic|ministr(y|ies)|mosque|synagogue|temple)\b",
    re.IGNORECASE,
)
_POLITICAL = re.compile(
    r"\b(candidate|campaign|ballot|referendum|election|vote for|re-?elect|political party|democratic party|"
    r"republican party|pac fundraiser|town hall for)\b",
    re.IGNORECASE,
)
# A positive sign that a resident can attend: the entry's own words name a public kind of event, or say it is open.
_PUBLIC = re.compile(
    r"\b(festival|concert|market|parade|5k|10k|run|race|ruck|ribbon cutting|celebration|plaza|tech or treat|"
    r"in the park|popsicles|lakes? day|disposal day|pick-?up|fair|expo|tour|class|workshop|open to the public|"
    r"free event|free, live|get tickets|show time|christmas|holiday|homecoming|symphony|ceremony)\b",
    re.IGNORECASE,
)
_START_CLOCK = re.compile(
    r"(\d{1,2}(?::\d{2})?\s*[ap]\.?m)\.?\s*(?:-|\u2013|until|to)\s*(?:\d|noon)",
    re.IGNORECASE,
)
_SHOW_TIME = re.compile(r"show time:?\s*(\d{1,2}(?::\d{2})?\s*[ap]\.?m)", re.IGNORECASE)


def _plain(fragment: str) -> str:
    return " ".join(
        html_lib.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))
        .replace("\xa0", " ")
        .split()
    )


def classify_entry(
    title: str, description: str, start: date, repeats: int, fetched_on: date
) -> str | None:
    """Why a widget entry is not served, or None when a resident can go to it. First matching rule wins."""
    if not title:
        return DROP_UNCLASSIFIED
    if _CLOSURE.search(title):
        return DROP_CLOSURE
    if _RESERVATION.search(title):
        return DROP_RESERVATION
    if _RELIGIOUS_TITLE.search(title) or _RELIGIOUS_HOST.search(description):
        return DROP_RELIGIOUS
    if _POLITICAL.search(title) or _POLITICAL.search(description):
        return DROP_POLITICAL
    if repeats >= REPEAT_MIN and (start - fetched_on).days > HORIZON_DAYS:
        return DROP_BEYOND_HORIZON
    if _PUBLIC.search(title) or _PUBLIC.search(description):
        return None
    return DROP_UNCLASSIFIED


def _entry_time(description: str) -> time | None:
    """The start time the entry's text prints: 'Show Time: 7:30 PM', else the first '6:00pm-8:00pm' / '7am until noon'."""
    m = _SHOW_TIME.search(description) or _START_CLOCK.search(description)
    return parse_time(m.group(1).replace(".", "")) if m else None


def parse_widget_events(html: str, base_url: str, fetched_on: date) -> list[CityEvent]:
    """Every entry of the page's calendar widget, classified (``kept`` / ``drop_reason``).

    The page may carry the same widget twice (month grid and list view); an entry is one (google_event_id, start,
    end), counted once. An all-day entry's end is exclusive (Google Calendar), so the last day is the day before.
    An entry with no readable date is dropped as ``no_date``; nothing is filled in.
    """
    raw: list[dict] = []
    seen: set[tuple] = set()
    for node in BeautifulSoup(html, "html.parser").select("[data-events]"):
        try:
            entries = json.loads(node.get("data-events") or "[]")
        except ValueError:
            continue
        for e in entries:
            if not isinstance(e, dict):
                continue
            ident = (
                e.get("google_event_id") or e.get("id"),
                e.get("start"),
                e.get("end"),
            )
            if ident in seen:
                continue
            seen.add(ident)
            raw.append(e)
    titles = Counter(" ".join((e.get("title") or "").split()).lower() for e in raw)
    out: list[CityEvent] = []
    for e in raw:
        title = " ".join(html_lib.unescape(e.get("title") or "").split())
        desc = _plain(e.get("description") or "")
        try:
            start = date.fromisoformat((e.get("start") or "")[:10])
        except ValueError:
            start = None
        key = f"{e.get('google_event_id') or e.get('id')}:{(e.get('start') or '')[:10]}"
        end: date | None = None
        if start and e.get("end"):
            try:
                last = date.fromisoformat(e["end"][:10])
                if e.get("allDay") == "yes":
                    last -= timedelta(days=1)
                end = last if last > start else None
            except ValueError:
                end = None
        reason = (
            DROP_NO_DATE
            if start is None
            else classify_entry(title, desc, start, titles[title.lower()], fetched_on)
        )
        out.append(
            CityEvent(
                title=title,
                date_text=(e.get("start") or "")[:10],
                event_date=start,  # type: ignore[arg-type]  # None only for a no_date entry, which is never served
                event_end_date=end,
                start_time=_entry_time(desc) if reason is None else None,
                source_url=base_url,
                linked_url=None,
                ticket_url=None,
                source_event_key=key,
                location_text=(e.get("location") or "").strip() or None,
                kept=reason is None,
                drop_reason=reason,
            )
        )
    return out


def count_by_reason(events: list[CityEvent]) -> Counter:
    return Counter("kept" if e.kept else (e.drop_reason or "unknown") for e in events)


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
-- #4426: the calendar widget's entries, all kept in bronze, with the rule's verdict.
ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS kept boolean NOT NULL DEFAULT true;
ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS drop_reason text;
ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS location_text text;
"""
UPSERT_SQL = f"""
INSERT INTO {TABLE} (city_calendar_id, source_event_key, raw_html_sha256, title, date_text, event_date,
    event_end_date, start_time, ticket_url, linked_url, source_url, listing_url, read_method, fetched_at,
    first_fetched_at, kept, drop_reason, location_text)
VALUES (%(city_calendar_id)s, %(source_event_key)s, %(raw_html_sha256)s, %(title)s, %(date_text)s, %(event_date)s,
    %(event_end_date)s, %(start_time)s, %(ticket_url)s, %(linked_url)s, %(source_url)s, %(listing_url)s,
    %(read_method)s, %(fetched_at)s, %(fetched_at)s, %(kept)s, %(drop_reason)s, %(location_text)s)
ON CONFLICT (city_calendar_id, source_event_key, raw_html_sha256) DO UPDATE SET
    fetched_at = EXCLUDED.fetched_at, title = EXCLUDED.title, date_text = EXCLUDED.date_text,
    event_date = EXCLUDED.event_date, event_end_date = EXCLUDED.event_end_date, start_time = EXCLUDED.start_time,
    ticket_url = EXCLUDED.ticket_url, linked_url = EXCLUDED.linked_url, source_url = EXCLUDED.source_url,
    kept = EXCLUDED.kept, drop_reason = EXCLUDED.drop_reason, location_text = EXCLUDED.location_text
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
            "kept": e.kept,
            "drop_reason": e.drop_reason,
            "location_text": e.location_text,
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
            if cal.read_method == "cards+widget":
                widget_events = parse_widget_events(
                    resp.text, str(resp.url), fetched_at.date()
                )
                counts = count_by_reason(widget_events)
                logger.info(
                    "{}: calendar widget {} entries, kept {}, dropped {}",
                    cal.city_calendar_id,
                    len(widget_events),
                    counts.get("kept", 0),
                    len(widget_events) - counts.get("kept", 0),
                )
                for reason, n in counts.most_common():
                    if reason != "kept":
                        logger.info("  dropped {:>4}  {}", n, reason)
                events += widget_events
            for e in (x for x in events if x.kept and x.location_text is None):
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
