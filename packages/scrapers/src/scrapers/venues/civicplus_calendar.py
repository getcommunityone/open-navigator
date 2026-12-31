"""The calendar on a CivicPlus government website: public meetings with their time and place, and city events (#5780).

    python -m scrapers.venues.civicplus_calendar --jurisdiction-id mountain_brook_0151696 --show     # dry run
    python -m scrapers.venues.civicplus_calendar --limit 100
    python -m scrapers.venues.civicplus_calendar --apply

A town that meets in person, with no video, still posts each meeting here: the board, the start time, the room and the
street address. One request gives a whole month (``/calendar.aspx?view=list&year=Y&month=M``), with every entry's
schema.org fields in the page, so no entry is opened on its own.

Sites: governments with a CivicPlus Agenda Center on record, largest first. Requests go through
:class:`scrapers.platforms.http.PoliteClient` (names ``open-navigator``, robots.txt, one at a time per host at least two
seconds apart, stops at a 403, 429 or bot check). ``/common/modules/icalendar/``, which these sites disallow, is never asked.

Every entry lands in ``bronze.bronze_city_event``. A meeting of the government's own board, council or commission has
``drop_reason = 'public_meeting'``: it is not an event to attend for fun, and ``upcoming_meeting`` reads it from there.
Everything else goes through :func:`scrapers.venues.city_calendar.classify_entry`. Nothing is filled in that the entry
doesn't print.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import re
import sys
import time as clock
from collections import Counter, deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Tag
from loguru import logger

from scrapers.platforms.http import PlatformFetchError, PoliteClient
from scrapers.venues.bronze import local_dsn
from scrapers.venues.city_calendar import (
    CREATE_SQL,
    DROP_CLOSURE,
    DROP_POLITICAL,
    DROP_RESERVATION,
    DROP_UNCLASSIFIED,
    TABLE,
    UPSERT_SQL,
    CityEvent,
    classify_entry,
)
from scrapers.venues.dates import MONTHS

READ_METHOD = "civicplus_list"
MEETING = "public_meeting"
OTHER_BODY = "other_organization"
MONTHS_AHEAD = 3  # this month and the next two
SITE_TIMEOUT_SECONDS = 180.0  # these sites often ask for 20 seconds between requests

_BODY = re.compile(
    r"\b(council|commission(?:ers)?|board|committee|authority|trustees|ald[ae]rm[ae]n|supervisors|select(?:men|board)|"
    r"public hearing|work ?session|town meeting|quorum court|fiscal court|commissioner'?s'? court|bocc|sub-?committee)\b",
    re.IGNORECASE,
)
# Not a public body's meeting, though the words are there: "Board Game Night", "Coffee with the Council", a deadline.
_NOT_A_MEETING = re.compile(
    r"\b(board games?|game board|(?:paddle|skate|surf|snow|score|white|cornhole) ?boards?|on board|boarding|"
    r"(?:coffee|lunch|breakfast|donuts|conversations?|meet|chat) with|meet (?:and|&) greet|open house|reception|"
    r"deadline|applications?|due|training|orientation|retreat registration|party|luncheon|banquet|"
    r"swearing|appreciation|recruitment|vacanc(?:y|ies)|office hours|celebration|giveaway|festival|fundraiser)\b",
    re.IGNORECASE,
)
_RENTAL_BODY = re.compile(r"\b(?:rental|maintenance|inspections?)\b.*\b(?:board|commission|committee|authority)\b", re.IGNORECASE)
# Someone else's board on the city's calendar.
_OTHER = re.compile(
    r"\b(chamber of commerce|chamber board|chamber|foundation|friends of|home ?owners|hoa|neighborhood association|rotary|"
    r"kiwanis|lions club|ministerial|alliance|museum board|ymca|booster|labor council|afl ?- ?cio|union|business council|"
    r"retirees?|veterans of|vfw|american legion|dav|scouts?)\b",
    re.IGNORECASE,
)
_SCHOOLS = re.compile(r"\b(board of education|school board|school committee|school district|isd|board of ed)\b", re.IGNORECASE)
# classify_entry was written for one city's arts calendar. A county's holds more: anything about voting stays out (AGENTS.md
# "Nonprofit and neutral"), and so do holidays, court dockets, staff courses and road closures, which nobody attends.
_VOTING = re.compile(r"\b(ballots?|elections?|voters?|voting|ranked choice|polling|runoff|primary|caucus|partisan)\b", re.IGNORECASE)
_NOT_AN_EVENT = re.compile(
    r"\b(dockets?|court holiday|(?:county|city|town|village|state|federal|observed) holiday|holiday (?:observed|schedules?|hours)|"
    r"officers?|patrol|first responders?|firearms?|certification|road closures?|satellite office|swearing|memorial service)\b|"
    r"^(?:merry )?(?:christmas|thanksgiving|new year'?s|presidents'? |independence|labor|memorial|veterans|martin luther king\W*(?:jr\W*)?s?)(?: ?day| ?eve| ?birthday)?\W*$",
    re.IGNORECASE,
)
_FULL_DATE = re.compile(rf"\b({'|'.join(MONTHS)})[a-z]*\s+(\d{{1,2}}),\s*(\d{{4}})", re.IGNORECASE)


@dataclass(frozen=True)
class Site:
    jurisdiction_id: str
    jurisdiction_type: str
    base_url: str  # "https://www.mtnbrook.org"

    @property
    def city_calendar_id(self) -> str:
        return f"civicplus:{self.jurisdiction_id}"

    @property
    def calendar_url(self) -> str:
        return f"{self.base_url}/calendar.aspx"

    def month_url(self, year: int, month: int) -> str:
        return f"{self.calendar_url}?view=list&year={year}&month={month}"


@dataclass
class Entry(CityEvent):
    address_text: str | None = None


@dataclass
class SiteResult:
    site: Site
    entries: list[Entry] = field(default_factory=list)
    outcome: str = "empty"  # read | empty | blocked | robots_disallowed | error ...
    detail: str = ""


def is_public_meeting(title: str, jurisdiction_type: str) -> bool | None:
    """True for a meeting of this government's own body, None for another organization's board, False for anything else."""
    if not _BODY.search(title) or _NOT_A_MEETING.search(title):
        return False
    if _OTHER.search(title) or (jurisdiction_type != "school_district" and _SCHOOLS.search(title)):
        return None
    return True


def _text(node: Tag | None) -> str:
    return " ".join(node.get_text(" ", strip=True).replace("\xa0", " ").replace("\u2009", " ").split()) if node else ""


def _verdict(title: str, description: str, start: date, jurisdiction_type: str, fetched_on: date) -> str | None:
    reason = classify_entry(title, description, start, 1, fetched_on)
    # A canceled meeting is not coming up, and a reserved room is not a meeting. "Rental Review Board" is one, though.
    if reason == DROP_CLOSURE or (reason == DROP_RESERVATION and not _RENTAL_BODY.search(title)):
        return reason
    meeting = is_public_meeting(title, jurisdiction_type)
    if meeting:
        return MEETING
    if meeting is None:
        return OTHER_BODY
    if reason is None and _VOTING.search(f"{title} {description}"):
        return DROP_POLITICAL
    return DROP_UNCLASSIFIED if reason is None and _NOT_AN_EVENT.search(title) else reason


def parse_month(html: str, site: Site, fetched_on: date) -> list[Entry]:
    """Every dated entry of one month's list view, in page order."""
    out: list[Entry] = []
    for link in BeautifulSoup(html or "", "html.parser").select('a[id^="eventTitle_"]'):
        item = link.find_parent("li")
        event_id = str(link["id"]).removeprefix("eventTitle_")
        title = _text(link)
        if item is None or not title or not event_id.isdigit():
            continue
        printed = _text(item.select_one(".date"))
        try:
            start = datetime.fromisoformat(_text(item.select_one('[itemprop="startDate"]')))
        except ValueError:
            continue
        # The list prints the time only when the entry has one; the hidden field gives midnight for "All Day".
        timed = bool(re.search(r"\d\s*[AP]M", printed, re.IGNORECASE))
        days = [date(int(y), MONTHS[m.lower()], int(d)) for m, d, y in _FULL_DATE.findall(printed)]
        last = days[-1] if days and days[-1] > start.date() else None
        address = item.select_one('[itemprop="address"]')
        street = _text(address.select_one('[itemprop="streetAddress"]')) if address else ""
        parts = [_text(address.select_one(f'[itemprop="{p}"]')) for p in ("addressLocality", "addressRegion", "postalCode")] if address else []
        # Every entry carries the city, state and ZIP by default. Only with a street is it an address.
        whole = f"{street}, {parts[0]}, {' '.join(p for p in parts[1:] if p)}".strip(", ") if street and parts and parts[0] else street
        description = _text(item.select_one('[itemprop="description"]'))
        reason = _verdict(title, description, start.date(), site.jurisdiction_type, fetched_on)
        out.append(
            Entry(
                title=title,
                date_text=printed,
                event_date=start.date(),
                event_end_date=last,
                start_time=time(start.hour, start.minute) if timed else None,
                source_url=urljoin(
                    site.base_url + "/",
                    f"Calendar.aspx?EID={event_id}&month={start.month}&year={start.year}&day={start.day}&calType=0",
                ),
                linked_url=None,
                ticket_url=None,
                source_event_key=f"{event_id}:{start.date().isoformat()}",
                location_text=_text(item.select_one(".eventLocation .name")) or None,
                kept=reason is None,
                drop_reason=reason,
                address_text=whole or None,
            )
        )
    return out


def months_from(day: date, count: int = MONTHS_AHEAD) -> list[tuple[int, int]]:
    first = day.year * 12 + day.month - 1
    return [((first + i) // 12, (first + i) % 12 + 1) for i in range(count)]


async def read_site(site: Site, client: PoliteClient, today: date) -> SiteResult:
    """The site's next months. Never raises; the first page that fails ends the visit."""
    result = SiteResult(site)
    seen: set[str] = set()
    for year, month in months_from(today):
        try:
            resp = await client.get(site.month_url(year, month))
        except (PlatformFetchError, ValueError) as exc:
            result.outcome, result.detail = str(getattr(exc, "status", "error")), str(exc)[:200]
            # An unfinished read would make the entries it did not reach look taken down.
            result.entries = []
            return result
        for entry in parse_month(resp.text, site, today):
            if entry.source_event_key not in seen:
                seen.add(entry.source_event_key)
                result.entries.append(entry)
    result.outcome = "read" if result.entries else "empty"
    return result


# --- The warehouse ---------------------------------------------------------------------------------------------------
ADDRESS_SQL = f"ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS address_text text"
SITES_SQL = """
SELECT DISTINCT ON (m.jurisdiction_id) m.jurisdiction_id, j.jurisdiction_type, m.url,
       (SELECT max(p.population) FROM public.jurisdictions p WHERE p.jurisdiction_id = m.jurisdiction_id) AS population
FROM bronze.bronze_jurisdiction_meeting_source m
JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
WHERE m.platform = 'civicplus_agenda_center'
  AND m.website_status IS DISTINCT FROM 'blocked'
  AND (%(ids)s::text[] IS NULL OR m.jurisdiction_id = ANY(%(ids)s))
  AND (%(ids)s::text[] IS NOT NULL OR NOT EXISTS (
        SELECT 1 FROM bronze.bronze_city_event e WHERE e.city_calendar_id = 'civicplus:' || m.jurisdiction_id
        AND e.fetched_at > now() - make_interval(days => %(reread_days)s)))
ORDER BY m.jurisdiction_id, length(m.url), m.url
"""


def base_url(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme or 'https'}://{parts.netloc}"


def ensure_table(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL AND EXISTS (SELECT 1 FROM information_schema.columns WHERE "
                    "table_schema = 'bronze' AND table_name = 'bronze_city_event' AND column_name = 'address_text')", (TABLE,))
        if not cur.fetchone()[0]:  # ALTER takes a lock, so only when it is needed
            cur.execute(CREATE_SQL)
            cur.execute(ADDRESS_SQL)
    conn.commit()


def select_sites(conn: Any, *, ids: Sequence[str] | None, limit: int | None, reread_days: int) -> list[Site]:
    with conn.cursor() as cur:
        cur.execute(SITES_SQL, {"ids": list(ids) if ids else None, "reread_days": reread_days})
        rows = sorted(cur.fetchall(), key=lambda r: (-(r[3] or 0), r[0]))
    return [Site(r[0], r[1], base_url(r[2])) for r in rows][:limit]


SAVE_SQL = (
    UPSERT_SQL.replace("drop_reason, location_text)", "drop_reason, location_text, address_text)")
    .replace("%(location_text)s)", "%(location_text)s, %(address_text)s)")
    .rstrip()
    + ", address_text = EXCLUDED.address_text"
)


def rows_for(result: SiteResult, fetched_at: datetime) -> list[dict[str, Any]]:
    """One row per entry. The version key is the entry's own words, not the page's, so reading an unchanged entry again
    renews its row instead of adding one."""
    out = []
    for e in result.entries:
        said = "|".join(str(v or "") for v in (e.title, e.date_text, e.start_time, e.location_text, e.address_text))
        out.append({
            "city_calendar_id": result.site.city_calendar_id, "source_event_key": e.source_event_key,
            "raw_html_sha256": hashlib.sha256(said.encode()).hexdigest(), "title": e.title, "date_text": e.date_text,
            "event_date": e.event_date, "event_end_date": e.event_end_date, "start_time": e.start_time, "ticket_url": None,
            "linked_url": None, "source_url": e.source_url, "listing_url": result.site.calendar_url, "read_method": READ_METHOD,
            "fetched_at": fetched_at, "kept": e.kept, "drop_reason": e.drop_reason, "location_text": e.location_text,
            "address_text": e.address_text,
        })
    return out


def save(conn: Any, result: SiteResult, fetched_at: datetime) -> int:
    """One site in one transaction, all with one ``fetched_at``: an entry with an older one has left the calendar."""
    rows = rows_for(result, fetched_at)
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(SAVE_SQL, row)
    conn.commit()
    return len(rows)


# --- The run ---------------------------------------------------------------------------------------------------------
#: These sites share CivicPlus's servers. When this many of the last BRAKE_WINDOW sites answered "too many requests"
#: (HTTP 429), the vendor is telling us to stop, not one town: the rest are left for another day (2026-12-30, #5780).
BRAKE_AFTER = 10
BRAKE_WINDOW = 50


def _too_many_requests(result: SiteResult) -> bool:
    return result.outcome == "blocked" and "http_429" in result.detail


async def run(sites: Sequence[Site], *, concurrency: int, on_result: Callable[[SiteResult], None], today: date,
              client: PoliteClient | None = None) -> Counter[str]:
    outcomes: Counter[str] = Counter()
    sem = asyncio.Semaphore(concurrency)
    recent: deque[bool] = deque(maxlen=BRAKE_WINDOW)
    started = clock.monotonic()
    async with client or PoliteClient(timeout_s=20.0) as polite:

        async def one(site: Site) -> None:
            async with sem:
                if sum(recent) >= BRAKE_AFTER:
                    outcomes["not_asked"] += 1
                    return
                try:
                    result = await asyncio.wait_for(read_site(site, polite, today), SITE_TIMEOUT_SECONDS)
                except TimeoutError:
                    result = SiteResult(site, outcome="timeout")
            on_result(result)
            outcomes[result.outcome] += 1
            braking = sum(recent) >= BRAKE_AFTER
            if not braking:
                recent.append(_too_many_requests(result))
                if sum(recent) >= BRAKE_AFTER:
                    logger.warning("{} of the last {} sites said too many requests: no more sites are asked this run",
                                   sum(recent), len(recent))
            n = sum(outcomes.values())
            if n % 50 == 0 or n == len(sites):
                rate = n / max(clock.monotonic() - started, 1e-9) * 3600
                logger.info("{}/{} sites, {:,.0f} an hour, {:.1f} h left; {}", n, len(sites), rate,
                            (len(sites) - n) / max(rate, 1e-9), dict(outcomes))

        await asyncio.gather(*(one(s) for s in sites))
    return outcomes


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scrapers.venues.civicplus_calendar",
                                 description="Read meetings and events from CivicPlus government calendars (#5780).")
    ap.add_argument("--jurisdiction-id", action="append", help="read this government, even if read lately (repeatable)")
    ap.add_argument("--limit", type=int, help="at most this many sites, largest first")
    ap.add_argument("--reread-days", type=int, default=6, help="skip a site read in the last N days (default 6)")
    ap.add_argument("--concurrency", type=int, default=8, help="sites at once, always one request at a time per host")
    ap.add_argument("--apply", action="store_true", help="save to bronze (default: read and count only)")
    ap.add_argument("--show", action="store_true", help="print each entry and what the rules made of it")
    ap.add_argument("--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)")
    args = ap.parse_args(argv)

    import psycopg2
    from dotenv import load_dotenv

    load_dotenv()
    conn = psycopg2.connect(local_dsn(args.dsn))
    try:
        if args.apply:
            ensure_table(conn)
        sites = select_sites(conn, ids=args.jurisdiction_id, limit=args.limit, reread_days=args.reread_days)
        conn.commit()
        logger.info("Reading {} sites, {} requests each{}", len(sites), MONTHS_AHEAD, "" if args.apply else " (dry run: nothing is saved)")
        verdicts: Counter[str] = Counter()

        def on_result(result: SiteResult) -> None:
            verdicts.update(e.drop_reason or "event" for e in result.entries)
            if args.show:
                for e in result.entries:
                    print(result.site.jurisdiction_id, e.event_date, e.start_time or "-", e.drop_reason or "event", e.title,
                          e.location_text or "-", e.address_text or "-", sep=" | ", flush=True)
            if args.apply:
                save(conn, result, datetime.now(UTC))

        outcomes = asyncio.run(run(sites, concurrency=args.concurrency, on_result=on_result, today=date.today()))
        logger.success("{} sites: {}; entries: {}", len(sites), dict(outcomes), dict(verdicts.most_common()))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
