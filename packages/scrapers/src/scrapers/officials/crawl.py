"""Read the council, commission and board pages government websites link to, and save their members (#3052).

    python -m scrapers.officials.read_pages --limit 100                      # dry run: read and count, write nothing
    python -m scrapers.officials.read_pages --states AL --apply
    python -m scrapers.officials.read_pages --jurisdiction-id mountain_brook_0151696 --apply

For each place, largest first:

1. the links the site survey saved whose words name the governing body ("City Council", ``bronze_jurisdiction_page_link``,
   kind ``officials``), at most two;
2. when there is none, or none of them lists members, the home page, then its "Government" page, for a link to the council.

3. when the council page names no mayor, the site's own "Mayor" page, if the council page or the "Government" page links
   one (#5907).

At most :data:`MAX_REQUESTS` pages a place. Every request goes through :class:`scrapers.platforms.http.PoliteClient`: it
names ``open-navigator``, reads robots.txt, asks one page at a time per host at least two seconds apart, tries the home line
once when the VPN is refused, and stops at a 403, 429 or bot check. No model is called.

A page that answers normally but holds only scripts (:func:`is_script_shell`) is opened once more in a headless browser that
names ``open-navigator`` too (#5904). A page that refused us is never opened that way.

Each page read is one row in ``bronze.bronze_official_page_read``, whether or not it listed anyone, so a stopped run
carries on and the layouts the rules can't read can be counted. Rows are added or renewed, never deleted. Every complete
council read is also kept under its date in ``bronze.bronze_official_roster_sighting`` (:mod:`scrapers.officials.history`).

``--due`` is the nightly list (#6065): a council we can read is read again every 7 days where we hold recorded meetings, and
every 30 elsewhere; a place that gave no council, every 30 or 90.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.officials.roster import (
    body_heading,
    council_links,
    government_menu_links,
    is_governing_link,
    mayor_links,
    mayor_of_page,
    names_a_mayor,
)
from scrapers.platforms.http import (
    Blocked,
    PlatformFetchError,
    PoliteClient,
    RobotsDisallowed,
)

READ_TABLE = "bronze.bronze_official_page_read"
MAX_REQUESTS = 5
PLACE_TIMEOUT_SECONDS = 150.0  # a site with a long crawl-delay or a hanging server never holds up the run
TYPES = ("municipality", "township", "county")
#: What a page gave: ``members``, ``no_members`` (a council page the rules can't read), ``not_governing_body``, or why
#: it wasn't read (``blocked``, ``robots``, ``error``). ``no_page``: the site links no council page we could find.
CREATE_READ_SQL = f"""
CREATE TABLE IF NOT EXISTS {READ_TABLE} (
    jurisdiction_id text NOT NULL,
    source_url      text NOT NULL,
    outcome         text NOT NULL,
    body_heading    text,
    members_found   integer NOT NULL DEFAULT 0,
    detail          text,
    fetched_at      timestamptz NOT NULL,
    CONSTRAINT bronze_official_page_read_pkey PRIMARY KEY (jurisdiction_id, source_url)
)
"""


@dataclass
class Place:
    jurisdiction_id: str
    name: str
    state_code: str
    website_url: str
    links: list[tuple[str, str]] = field(default_factory=list)  # (url, link text) the survey saved


@dataclass
class PlaceResult:
    place: Place
    people: list[dict[str, Any]] = field(default_factory=list)
    reads: list[dict[str, Any]] = field(default_factory=list)

    @property
    def outcome(self) -> str:
        outcomes = [r["outcome"] for r in self.reads]
        for best in ("members", "blocked", "robots", "error", "no_members"):
            if best in outcomes:
                return best
        return "no_page"


def saved_council_links(place: Place) -> list[str]:
    """The saved links that name the governing body, council pages before a bare "Mayor and Council" menu, at most two."""
    urls = [u for u, text in place.links if is_governing_link(text)]
    return list(dict.fromkeys(urls))[:2]


SHELL_TEXT_CHARS = 200  # a page with less text than this, and scripts, is waiting for a browser to build it


def is_script_shell(html: str) -> bool:
    """True for a page that is only scripts: next to no words, and no links, until a browser runs it."""
    soup = BeautifulSoup(html or "", "html.parser")
    if not soup.find("script") or soup.find("a", href=True):
        return False
    body = soup.body or soup
    for tag in body.find_all(["script", "style", "noscript", "template"]):
        tag.decompose()
    return len(body.get_text(" ", strip=True)) < SHELL_TEXT_CHARS


async def read_place(place: Place, client: PoliteClient, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> PlaceResult:
    """Read one place's council page, following the site's own links to it. Never raises."""
    from scrapers.officials.read_pages import ROSTER_EXTRACTOR, page_people

    result = PlaceResult(place)
    done: set[str] = set()
    pages: list[tuple[str, str]] = []  # (html, final url) of each page read so far

    async def fetch(url: str) -> tuple[str, str] | None:
        """(html, final url), or None with the reason recorded."""
        done.add(url)
        try:
            resp = await client.get(url)
        except Blocked as exc:
            outcome, detail = "blocked", str(exc)
        except RobotsDisallowed as exc:
            outcome, detail = "robots", str(exc)
        except (PlatformFetchError, ValueError) as exc:
            outcome, detail = "error", str(exc)
        else:
            if "html" in resp.headers.get("content-type", "html").lower():
                html, final = resp.text, str(resp.url)
                try:
                    if is_script_shell(html):
                        html, final = await client.render(final)
                    pages.append((html.replace("\x00", ""), final))
                    return pages[-1]
                except Blocked as exc:
                    outcome, detail = "blocked", str(exc)
                except PlatformFetchError as exc:
                    outcome, detail = "error", str(exc)
            else:
                outcome, detail = "error", "not an HTML page"
        result.reads.append(_read_row(place, url, outcome, now(), detail=detail[:300]))
        return None

    async def read(url: str) -> bool:
        page = await fetch(url)
        if page is None:
            return False
        html, final = page
        at = now()
        try:
            rows = page_people(html, url, place.jurisdiction_id, at)
            heading = body_heading(BeautifulSoup(html, "html.parser"))
        except Exception as exc:  # noqa: BLE001 - one page's markup never stops the run
            logger.warning("{}: could not read {} ({!r})", place.jurisdiction_id, final, exc)
            result.reads.append(_read_row(place, url, "error", at, detail=f"parser: {exc!r}"[:300]))
            return False
        members = sum(r["extractor"] == ROSTER_EXTRACTOR for r in rows)
        outcome = "members" if members else "no_members" if heading else "not_governing_body"
        # Where a link forwards to, archive.org keeps the page's copies under that address (#6065).
        moved = final if final.rstrip("/") != url.rstrip("/") else None
        result.reads.append(_read_row(place, url, outcome, at, heading=heading, members=members, detail=moved and moved[:300]))
        result.people += rows
        if members and not names_a_mayor([r["title"] or "" for r in rows if r["extractor"] == ROSTER_EXTRACTOR]):
            await read_mayor(at)
        return bool(members)

    async def read_mayor(at: datetime) -> None:
        """The mayor from a page of their own. Saved with the council's read time: one read of one government."""
        links = [u for page in pages for u in mayor_links(*page)]
        if not links:
            menus = [u for page in pages for u in government_menu_links(*page)]
            for menu in [u for u in menus if u not in done and left() > 1][:1]:
                page = await fetch(menu)
                links = mayor_links(*page) if page else []
        for url in [u for u in links[:1] if u not in done and left() > 0]:
            page = await fetch(url)
            if page is None:
                return
            mayor = mayor_of_page(page[0], place.name)
            result.reads.append(_read_row(place, url, "members" if mayor else "no_members", at, heading="Mayor", members=int(bool(mayor))))
            if mayor:
                result.people.append({
                    "jurisdiction_id": place.jurisdiction_id, "source_url": url, "full_name": mayor.name, "title": mayor.title,
                    "office": mayor.body, "email": None, "phone": None, "extractor": ROSTER_EXTRACTOR, "fetched_at": at,
                })

    def left() -> int:
        return MAX_REQUESTS - len(done)

    for url in saved_council_links(place):
        if await read(url):
            return result
    if result.outcome == "blocked":
        return result
    home = await fetch(place.website_url)
    if home is None:
        return result
    candidates = council_links(*home)
    if not candidates:
        for menu in government_menu_links(*home)[:1]:
            page = await fetch(menu)
            candidates = council_links(*page) if page else []
    for url in candidates:
        if url in done:
            continue
        if left() <= 0 or await read(url):
            break
    return result


def _read_row(place: Place, url: str, outcome: str, at: datetime, *, heading: str | None = None, members: int = 0,
              detail: str | None = None) -> dict[str, Any]:
    return {
        "jurisdiction_id": place.jurisdiction_id, "source_url": url, "outcome": outcome, "body_heading": heading,
        "members_found": members, "detail": detail, "fetched_at": at,
    }


# --- The warehouse ---------------------------------------------------------------------------------------------------
SELECT_SQL = """
SELECT j.jurisdiction_id, j.name, j.state_code, w.website_url,
       COALESCE((SELECT json_agg(json_build_array(l.url, COALESCE(l.link_text, '')) ORDER BY length(l.url), l.url)
                 FROM bronze.bronze_jurisdiction_page_link l
                 WHERE l.jurisdiction_id = j.jurisdiction_id AND l.kind = 'officials'), '[]'::json) AS links
FROM intermediate.int_jurisdictions j
JOIN intermediate.int_jurisdiction_best_website w ON w.jurisdiction_id = j.jurisdiction_id
WHERE w.website_url IS NOT NULL
  AND (%(ids)s::text[] IS NULL OR j.jurisdiction_id = ANY(%(ids)s))
  AND (%(ids)s::text[] IS NOT NULL OR (
        j.jurisdiction_type = ANY(%(types)s)
        AND (%(states)s::text[] IS NULL OR j.state_code = ANY(%(states)s))
        AND NOT EXISTS (SELECT 1 FROM bronze.bronze_official_page_read r WHERE r.jurisdiction_id = j.jurisdiction_id
                        AND r.fetched_at > now() - make_interval(days => %(reread_days)s))
        AND NOT EXISTS (SELECT 1 FROM bronze.bronze_jurisdiction_meeting_source m
                        WHERE m.jurisdiction_id = j.jurisdiction_id
                          AND m.website_status IN ('blocked', 'robots_disallowed', 'missing'))))
ORDER BY (SELECT max(p.population) FROM public.jurisdictions p WHERE p.jurisdiction_id = j.jurisdiction_id) DESC NULLS LAST,
         j.jurisdiction_id
LIMIT %(limit)s
"""

#: The nightly list. ``days``: how long a place's last read stands, from what it gave and whether we hold its meetings.
DUE_SQL = """
WITH last_read AS (
    SELECT jurisdiction_id, max(fetched_at) AS read_at, bool_or(outcome = 'members') AS has_council
    FROM bronze.bronze_official_page_read GROUP BY 1
), recorded AS (
    SELECT DISTINCT jurisdiction_id FROM public.recorded_meeting_year
    WHERE meeting_year::int >= extract(year FROM now())::int - 1
), place AS (
    SELECT j.jurisdiction_id, j.name, j.state_code, w.website_url, r.read_at, m.jurisdiction_id IS NOT NULL AS is_recorded,
           COALESCE(r.has_council, false) AS has_council,
           CASE WHEN r.has_council AND m.jurisdiction_id IS NOT NULL THEN 7
                WHEN r.has_council OR m.jurisdiction_id IS NOT NULL THEN 30 ELSE 90 END AS days
    FROM intermediate.int_jurisdictions j
    JOIN intermediate.int_jurisdiction_best_website w ON w.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN last_read r ON r.jurisdiction_id = j.jurisdiction_id
    LEFT JOIN recorded m ON m.jurisdiction_id = j.jurisdiction_id
    WHERE w.website_url IS NOT NULL
      AND j.jurisdiction_type = ANY(%(types)s)
      AND (%(states)s::text[] IS NULL OR j.state_code = ANY(%(states)s))
      AND NOT EXISTS (SELECT 1 FROM bronze.bronze_jurisdiction_meeting_source s
                      WHERE s.jurisdiction_id = j.jurisdiction_id
                        AND s.website_status IN ('blocked', 'robots_disallowed', 'missing'))
), due AS (
    SELECT p.*, (SELECT max(q.population) FROM public.jurisdictions q WHERE q.jurisdiction_id = p.jurisdiction_id) AS population
    FROM place p
    -- Six hours early, so a place read late one night is not a day late the week after.
    WHERE p.read_at IS NULL OR p.read_at < now() - make_interval(days => p.days) + interval '6 hours'
    ORDER BY p.is_recorded DESC, p.has_council DESC, population DESC NULLS LAST, p.jurisdiction_id
    LIMIT %(limit)s
)
SELECT d.jurisdiction_id, d.name, d.state_code, d.website_url,
       COALESCE((SELECT json_agg(json_build_array(l.url, COALESCE(l.link_text, '')) ORDER BY length(l.url), l.url)
                 FROM bronze.bronze_jurisdiction_page_link l
                 WHERE l.jurisdiction_id = d.jurisdiction_id AND l.kind = 'officials'), '[]'::json) AS links
FROM due d
ORDER BY d.is_recorded DESC, d.has_council DESC, d.population DESC NULLS LAST, d.jurisdiction_id
"""


def select_due(conn: Any, *, states: Sequence[str] | None, types: Sequence[str], limit: int | None) -> list[Place]:
    with conn.cursor() as cur:
        cur.execute(DUE_SQL, {"states": list(states) if states else None, "types": list(types), "limit": limit})
        return [Place(r[0], r[1], r[2], r[3], [(u, t) for u, t in r[4]]) for r in cur.fetchall()]


def select_places(conn: Any, *, ids: Sequence[str] | None, states: Sequence[str] | None, types: Sequence[str],
                  limit: int | None, reread_days: int) -> list[Place]:
    with conn.cursor() as cur:
        cur.execute(SELECT_SQL, {"ids": list(ids) if ids else None, "states": list(states) if states else None,
                                 "types": list(types), "limit": limit, "reread_days": reread_days})
        return [Place(r[0], r[1], r[2], r[3], [(u, t) for u, t in r[4]]) for r in cur.fetchall()]


def ensure_tables(conn: Any) -> None:
    from scrapers.officials.history import CREATE_SIGHTING_SQL
    from scrapers.officials.read_pages import CREATE_TABLE_SQL

    with conn.cursor() as cur:
        cur.execute(CREATE_TABLE_SQL)
        cur.execute(CREATE_READ_SQL)
        cur.execute(CREATE_SIGHTING_SQL)
    conn.commit()


def _upsert_sql(table: str, columns: Sequence[str], key: Sequence[str]) -> str:
    rest = [c for c in columns if c not in key]
    return (
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(f'%({c})s' for c in columns)}) "
        f"ON CONFLICT ({', '.join(key)}) DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in rest)}"
    )


READ_COLUMNS = ("jurisdiction_id", "source_url", "outcome", "body_heading", "members_found", "detail", "fetched_at")


def save(conn: Any, result: PlaceResult) -> None:
    """One place in one transaction."""
    from scrapers.officials.history import WEBSITE, insert_sightings, sightings
    from scrapers.officials.read_pages import COLUMNS, TABLE

    reads = result.reads or [_read_row(result.place, result.place.website_url, "no_page", datetime.now(UTC))]
    with conn.cursor() as cur:
        for row in result.people:
            cur.execute(_upsert_sql(TABLE, COLUMNS, ("jurisdiction_id", "source_url", "full_name")), row)
        insert_sightings(cur, sightings(result.people, WEBSITE))
        for row in reads:
            cur.execute(_upsert_sql(READ_TABLE, READ_COLUMNS, ("jurisdiction_id", "source_url")), row)
    conn.commit()


# --- The run ---------------------------------------------------------------------------------------------------------
async def run(places: Sequence[Place], *, concurrency: int, on_result: Callable[[PlaceResult], None],
              client: PoliteClient | None = None, max_minutes: float = 0) -> Counter[str]:
    """Read the places; after ``max_minutes`` no new one is started (0: no limit)."""
    outcomes: Counter[str] = Counter()
    sem = asyncio.Semaphore(concurrency)
    started = time.monotonic()

    async with client or PoliteClient(timeout_s=20.0) as polite:

        async def one(place: Place) -> None:
            async with sem:
                if max_minutes and time.monotonic() - started > max_minutes * 60:
                    return
                try:
                    result = await asyncio.wait_for(read_place(place, polite), PLACE_TIMEOUT_SECONDS)
                except TimeoutError:
                    result = PlaceResult(place, reads=[_read_row(place, place.website_url, "error", datetime.now(UTC),
                                                                 detail=f"not finished in {PLACE_TIMEOUT_SECONDS:.0f} s")])
            on_result(result)
            outcomes[result.outcome] += 1
            n = sum(outcomes.values())
            if n % 50 == 0 or n == len(places):
                rate = n / max(time.monotonic() - started, 1e-9) * 3600
                logger.info("{}/{} places, {:,.0f} an hour, {:.1f} h left; {}", n, len(places), rate,
                            (len(places) - n) / max(rate, 1e-9), dict(outcomes))

        await asyncio.gather(*(one(p) for p in places))
    return outcomes


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m scrapers.officials.read_pages",
                                 description="Read council, commission and board members from government websites (#3052).")
    ap.add_argument("--jurisdiction-id", action="append", help="read this place, even if read before (repeatable)")
    ap.add_argument("--states", help="only these state codes, comma-separated")
    ap.add_argument("--types", default=",".join(TYPES), help=f"comma-separated (default {','.join(TYPES)})")
    ap.add_argument("--limit", type=int, help="at most this many places, largest first")
    ap.add_argument("--reread-days", type=int, default=90, help="skip a place read in the last N days (default 90)")
    ap.add_argument("--concurrency", type=int, default=16, help="places at once, always one request at a time per host")
    ap.add_argument("--due", action="store_true", help="the nightly list: every 7, 30 or 90 days, recorded places first")
    ap.add_argument("--max-minutes", type=float, default=0, help="start no new place after N minutes (default: no limit)")
    ap.add_argument("--summary-file", type=Path, help="write what the run did to this JSON file")
    ap.add_argument("--apply", action="store_true", help="save to bronze (default: read and count only)")
    ap.add_argument("--show", action="store_true", help="print each member found")
    ap.add_argument("--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2
    from dotenv import load_dotenv

    from scrapers.officials.read_pages import ROSTER_EXTRACTOR
    from scrapers.venues.bronze import local_dsn

    args = build_parser().parse_args(argv)
    types = [t.strip() for t in args.types.split(",") if t.strip()]
    if set(types) - set(TYPES):
        build_parser().error(f"--types must be some of {', '.join(TYPES)}")
    load_dotenv()
    conn = psycopg2.connect(local_dsn(args.dsn))
    try:
        ensure_tables(conn)
        states = [s.strip().upper() for s in args.states.split(",") if s.strip()] if args.states else None
        if args.due:
            places = select_due(conn, states=states, types=types, limit=args.limit)
        else:
            places = select_places(
                conn, ids=args.jurisdiction_id, types=types, limit=args.limit, reread_days=args.reread_days, states=states
            )
        conn.commit()  # no transaction stays open while the pages are read
        logger.info("Reading {} places{}", len(places), "" if args.apply else " (dry run: nothing is saved)")
        members = 0

        def on_result(result: PlaceResult) -> None:
            nonlocal members
            found = [p for p in result.people if p["extractor"] == ROSTER_EXTRACTOR]
            members += len(found)
            if args.show:
                for p in found:
                    print(f"{result.place.name}, {result.place.state_code} | {p['full_name']} | {p['title']} | {p['source_url']}", flush=True)
            if args.apply:
                save(conn, result)

        outcomes = asyncio.run(run(places, concurrency=args.concurrency, on_result=on_result,
                                   max_minutes=args.max_minutes))
        read = sum(outcomes.values())
        logger.success("{} of {} places read: {}; {} members found", read, len(places), dict(outcomes), members)
        if args.summary_file:
            args.summary_file.parent.mkdir(parents=True, exist_ok=True)
            args.summary_file.write_text(json.dumps({
                "places_due": len(places), "places_read": read, "places_left": len(places) - read, "members_found": members,
                "councils_read": outcomes["members"], "refused": outcomes["blocked"], "errors": outcomes["error"],
            }), encoding="utf-8")
    finally:
        conn.close()
    return 0
