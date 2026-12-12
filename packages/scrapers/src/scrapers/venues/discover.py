"""Discover public venues of a state's cities (#3380 part 2).

    python -m scrapers.venues.discover --state AL --dry-run
    python -m scrapers.venues.discover --state AL --layer meetings
    python -m scrapers.venues.discover --state AL --layer city_site --concurrency 8

Layer ``meetings``: place names in our own meeting readings (``gold.meeting_reading_mention``), venue-like by code
pattern, spelling variants merged, meetings counted (readings plus transcript phrase matches in
``gold.event_documents``). Layer ``city_site``: each city's own website (a government site: identifies as
open-navigator, robots.txt read, one request at a time per hostname at least 2 s apart, a 403 or 429 stops that
site, no login or bot-check bypass, no headless browser). CivicPlus sites get ``/Facilities`` and ``/calendar.aspx``
read; any other platform is recorded by name with the homepage's own calendar link. At most 6 requests a city
(robots.txt included); every raw response is cached under ``data/cache/venues/``.

Both layers write ``bronze.bronze_venue_candidate`` (and ``bronze.bronze_venue_city_site``) in the local warehouse.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from dotenv import load_dotenv
from loguru import logger

from scrapers.platforms.http import Blocked, PlatformFetchError
from scrapers.venues import candidates
from scrapers.venues.bronze import local_dsn
from scrapers.venues.citysite import (
    detect_platform,
    homepage_calendar_link,
    looks_like_ics,
    parse_calendar_feeds,
    parse_facilities,
)
from scrapers.venues.fetch import VenueFetcher
from scrapers.venues.names import (
    Mention,
    distinguishing_tokens,
    looks_like_person,
    matches_seed,
    merge_variants,
    normalize,
    venue_kind,
)
from scrapers.venues.registry import ROOT, load_venues

CACHE_DIR = Path(
    os.environ.get("VENUE_CACHE_DIR") or ROOT / "data" / "cache" / "venues"
)
MAX_REQUESTS_PER_CITY = 6
MENTION_KINDS = ("place", "organization", "project")
MENTION_SQL = """
SELECT m.mention_text, m.jurisdiction_id, m.video_id, m.mention_kind
FROM gold.meeting_reading_mention m
WHERE m.state_code = %(state)s AND m.jurisdiction_id IS NOT NULL
  AND (m.mention_kind = 'person'
       OR (m.mention_kind = ANY(%(kinds)s) AND m.mention_text ~* %(prefilter)s))
"""
MENTION_PREFILTER = (
    r"(amphi\s?theat|band\s?shell|performing\s+art|civic\s+cent|coliseum|arena|auditorium|"
    r"(community|rec|recreation|senior|youth|cultural|event|convention|conference)\s+cent|"
    r"fair\s?ground|plaza|stage|park)"
)
TRANSCRIPT_SQL = """
SELECT count(DISTINCT d.video_id), array_agg(DISTINCT d.video_id)
FROM gold.event_documents d
WHERE d.state_code = %(state)s AND d.jurisdiction_name = %(juris)s
  AND d.content_tsv @@ ({tsq})
"""
CITY_SQL = """
SELECT jurisdiction_id, name, website_url
FROM gold.jurisdictions
WHERE state_code = %(state)s AND jurisdiction_type = 'city' AND website_url IS NOT NULL
ORDER BY jurisdiction_id
"""


# --------------------------------------------------------------------------- layer 3: meetings


def discover_from_mentions(state: str, dsn: str | None) -> list[dict]:
    import psycopg2

    seeds = load_venues()
    fetched_at = datetime.now(UTC)
    with psycopg2.connect(local_dsn(dsn)) as conn, conn.cursor() as cur:
        cur.execute(
            MENTION_SQL,
            {
                "state": state,
                "kinds": list(MENTION_KINDS),
                "prefilter": MENTION_PREFILTER,
            },
        )
        raw = cur.fetchall()
        cur.execute(
            "SELECT jurisdiction_id, name FROM gold.jurisdictions WHERE state_code = %s",
            (state,),
        )
        juris_name = dict(cur.fetchall())
        person_names = {normalize(t) for t, _, _, k in raw if k == "person"}
        mentions = [
            Mention(t, j, v)
            for t, j, v, k in raw
            if k != "person" and normalize(t) not in person_names
        ]
        clusters = merge_variants(mentions)
        rows: list[dict] = []
        for cl in clusters:
            names = sorted(cl.variants)
            videos = set(cl.video_ids)
            name = juris_name.get(cl.jurisdiction_id)
            if name and (
                cl.kind != "park" or len(distinguishing_tokens(cl.canonical_name)) >= 2
            ):
                tsq = " || ".join(
                    [
                        f"phraseto_tsquery('english', %(n{i})s)"
                        for i in range(len(names))
                    ]
                )
                params = {"state": state, "juris": name} | {
                    f"n{i}": n for i, n in enumerate(names)
                }
                cur.execute(TRANSCRIPT_SQL.format(tsq=tsq), params)
                _, vids = cur.fetchone()
                videos |= set(vids or [])
            seed_hit = next(
                (
                    s.venue_id
                    for s in seeds
                    if s.jurisdiction_id == cl.jurisdiction_id
                    and matches_seed(names, [s.venue_name, *s.name_variants])
                ),
                None,
            )
            rows.append(
                {
                    "source": "meeting",
                    "jurisdiction_id": cl.jurisdiction_id,
                    "candidate_key": cl.key.replace(" ", "_"),
                    "name": cl.canonical_name,
                    "name_variants": names,
                    "venue_kind": cl.kind,
                    "state_code": state,
                    "evidence": sorted(videos)[:50],
                    "meeting_count": len(videos),
                    "address": None,
                    "page_url": None,
                    "calendar_url": None,
                    "calendar_feed_url": None,
                    "matched_venue_id": seed_hit,
                    "fetched_at": fetched_at,
                }
            )
    logger.info(
        "meetings: {} venue candidates from {} mentions", len(rows), len(mentions)
    )
    return rows


# --------------------------------------------------------------------------- layer 4: city sites


@dataclass
class CityResult:
    site: dict
    candidates: list[dict] = field(default_factory=list)


class CityReader:
    """One city's reads: cache first, then the shared polite fetcher; counts the requests it makes."""

    def __init__(
        self, fetcher: VenueFetcher, state: str, jurisdiction_id: str, cache_root: Path
    ) -> None:
        self.f = fetcher
        self.dir = cache_root / state / jurisdiction_id
        self.requests = 0

    async def get(self, name: str, url: str) -> tuple[str | None, str]:
        """(body or None, final url). Raises Blocked on a 403/429 (cached, so a re-run never retries)."""
        body_f, err_f = self.dir / f"{name}.html", self.dir / f"{name}.err"
        if body_f.exists():
            meta = (
                (self.dir / f"{name}.url").read_text()
                if (self.dir / f"{name}.url").exists()
                else url
            )
            return body_f.read_text(encoding="utf-8", errors="replace"), meta
        if err_f.exists():
            kind = err_f.read_text().split(":", 1)[0]
            if kind == "blocked":
                raise Blocked(f"{url}: cached block")
            return None, url
        if self.requests + 1 >= MAX_REQUESTS_PER_CITY + 1:
            return None, url
        self.dir.mkdir(parents=True, exist_ok=True)
        if self.requests == 0:
            self.requests = 1  # the host's robots.txt, read once before the first page
        self.requests += 1
        try:
            resp = await self.f.get(url)
        except Blocked as exc:
            err_f.write_text(f"blocked:{exc}")
            raise
        except PlatformFetchError as exc:
            if exc.status == "robots_disallowed":
                err_f.write_text(f"{exc.status}:{exc}")
            return None, url
        body_f.write_text(resp.text, encoding="utf-8")
        (self.dir / f"{name}.url").write_text(str(resp.url))
        return resp.text, str(resp.url)


def _origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


async def read_city(
    fetcher: VenueFetcher,
    state: str,
    jurisdiction_id: str,
    website_url: str,
    cache_root: Path,
    now: datetime | None = None,
) -> CityResult:
    now = now or datetime.now(UTC)
    reader = CityReader(fetcher, state, jurisdiction_id, cache_root)
    site = {
        "jurisdiction_id": jurisdiction_id,
        "state_code": state,
        "website_url": website_url,
        "platform": None,
        "calendar_url": None,
        "calendar_feed_url": None,
        "facilities_url": None,
        "facility_count": 0,
        "requests": 0,
        "status": "ok",
        "fetched_at": now,
    }
    out = CityResult(site)
    try:
        html, final = await reader.get("home", website_url)
        if html is None:
            site["status"] = "unreachable"
            return out
        origin = _origin(final)
        platform = site["platform"] = detect_platform(html)
        site["calendar_url"] = homepage_calendar_link(html, final)
        if platform != "civicplus":
            return out
        fac_html, fac_url = await reader.get(
            "facilities", urljoin(origin, "/Facilities")
        )
        facilities = parse_facilities(fac_html, fac_url) if fac_html else []
        if facilities:
            site["facilities_url"] = fac_url
            site["facility_count"] = len(facilities)
        cal_html, cal_url = await reader.get(
            "calendar", urljoin(origin, "/calendar.aspx")
        )
        feeds = parse_calendar_feeds(cal_html, cal_url) if cal_html else None
        if cal_html:
            site["calendar_url"] = cal_url
        feed_url = feeds.feed_url if feeds else None
        if cal_html and not feed_url:
            probe, probe_url = await reader.get(
                "ics_probe", urljoin(origin, "/iCalendar.aspx")
            )
            if probe and looks_like_ics(probe):
                feed_url = probe_url
        site["calendar_feed_url"] = feed_url
        for fac in facilities:
            if looks_like_person(fac.name):
                continue
            out.candidates.append(
                {
                    "source": "city_site",
                    "jurisdiction_id": jurisdiction_id,
                    "candidate_key": normalize(fac.name).replace(" ", "_")
                    or fac.page_url,
                    "name": fac.name,
                    "name_variants": [fac.name],
                    "venue_kind": venue_kind(fac.name),
                    "state_code": state,
                    "evidence": [fac.page_url],
                    "meeting_count": 0,
                    "address": fac.address,
                    "page_url": fac.page_url,
                    "calendar_url": site["calendar_url"],
                    "calendar_feed_url": feed_url,
                    "matched_venue_id": None,
                    "fetched_at": now,
                }
            )
    except Blocked as exc:
        logger.warning("{}: blocked, stopping this site: {}", jurisdiction_id, exc)
        site["status"] = "blocked"
    except PlatformFetchError as exc:
        site["status"] = exc.status
    finally:
        site["requests"] = reader.requests
    return out


async def discover_city_sites(
    state: str,
    dsn: str | None,
    concurrency: int,
    limit: int | None,
    cache_root: Path = CACHE_DIR,
) -> tuple[list[dict], list[dict]]:
    import psycopg2

    with psycopg2.connect(local_dsn(dsn)) as conn, conn.cursor() as cur:
        cur.execute(CITY_SQL, {"state": state})
        cities = cur.fetchall()
    if limit:
        cities = cities[:limit]
    seeds = load_venues()
    run_at = datetime.now(
        UTC
    )  # one timestamp for the run: staging keeps a source's newest run
    sem = asyncio.Semaphore(max(1, concurrency))
    done = 0
    # One shared fetcher: its pacing is keyed on the requested hostname, so two cities on one host never overlap.
    async with VenueFetcher(use_vpn_bypass=True) as fetcher:

        async def one(jid: str, _name: str, url: str) -> CityResult:
            nonlocal done
            async with sem:
                res = await read_city(fetcher, state, jid, url, cache_root, run_at)
            done += 1
            if done % 25 == 0:
                logger.info("city sites: {}/{} read", done, len(cities))
            return res

        results = await asyncio.gather(*(one(*c) for c in cities))
    sites, rows = [], []
    for r in results:
        sites.append(r.site)
        for row in r.candidates:
            row["matched_venue_id"] = next(
                (
                    s.venue_id
                    for s in seeds
                    if s.jurisdiction_id == row["jurisdiction_id"]
                    and matches_seed([row["name"]], [s.venue_name, *s.name_variants])
                ),
                None,
            )
            rows.append(row)
    return sites, rows


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--state", required=True, help="two-letter state code, e.g. AL")
    ap.add_argument(
        "--layer", choices=("meetings", "city_site"), help="one layer (default: both)"
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="read and report, write nothing to the warehouse",
    )
    ap.add_argument(
        "--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)"
    )
    ap.add_argument(
        "--concurrency",
        type=int,
        default=8,
        help="cities read at once (default 8, max 8)",
    )
    ap.add_argument(
        "--limit", type=int, help="only the first N cities (city_site layer)"
    )
    args = ap.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z]{2}", args.state):
        ap.error("--state is a two-letter code")
    state = args.state.upper()
    load_dotenv()
    layers = [args.layer] if args.layer else ["meetings", "city_site"]

    async def run() -> None:
        tasks = []
        if "city_site" in layers:
            tasks.append(
                asyncio.create_task(
                    discover_city_sites(
                        state, args.dsn, min(args.concurrency, 8), args.limit
                    )
                )
            )
        if "meetings" in layers:
            rows = await asyncio.to_thread(discover_from_mentions, state, args.dsn)
            logger.info(
                "meetings: top {}", [(r["name"], r["meeting_count"]) for r in rows[:5]]
            )
            if not args.dry_run:
                logger.success(
                    "meetings: {} rows into {}",
                    candidates.load_candidates(rows, args.dsn),
                    candidates.CANDIDATE_TABLE,
                )
        if tasks:
            sites, rows = await tasks[0]
            by_platform: dict[str, int] = {}
            for s in sites:
                by_platform[s["platform"] or s["status"]] = (
                    by_platform.get(s["platform"] or s["status"], 0) + 1
                )
            logger.info(
                "city sites: {} read, platforms {}, {} with a feed, {} facilities",
                len(sites), by_platform, sum(1 for s in sites if s["calendar_feed_url"]), len(rows),
            )  # fmt: skip
            if not args.dry_run:
                candidates.load_city_sites(sites, args.dsn)
                logger.success(
                    "city sites: {} rows into {}",
                    candidates.load_candidates(rows, args.dsn),
                    candidates.CANDIDATE_TABLE,
                )

    asyncio.run(run())
    return 0


if __name__ == "__main__":
    sys.exit(main())
