"""Land transitionalhousing.org listings in bronze (#2288).

    python -m ingestion.shelters.transitionalhousing                        # every state, resuming
    python -m ingestion.shelters.transitionalhousing --state alabama        # one state (repeatable)
    python -m ingestion.shelters.transitionalhousing --state alabama --max-cities 2 --dry-run
    python -m ingestion.shelters.transitionalhousing --restart              # forget saved progress
    python -m ingestion.shelters.transitionalhousing --dsn URL              # write somewhere other than the local warehouse

The site has no JSON endpoint. Its home page links ``/state/<state>``, each state page links
``/ci/<st>-<city>``, and each city page carries one schema.org ``LocalBusiness`` JSON-LD block per
listing, so no detail page is fetched. robots.txt (checked 2026-12-23) disallows ``/li/`` (the
detail pages), ``/photos/``, ``/templates/`` and sets ``Crawl-delay: 10``: we never request
``/li/``, we only read its slugs from the links on the city page, and we wait 10 seconds between
requests. Identified as ``open-navigator``. A 403 or 429 stops the run (progress saved); a network
error is retried once after a pause. There is no proxy or home-line fallback.

The JSON-LD has no id of its own, so each listing is keyed by the ``/li/<slug>`` link next to it
on the city page (the same order). When a city page's links and JSON-LD blocks differ in number,
that city is skipped and logged rather than guessing a pairing.

Each listing lands as one raw JSONB record in ``bronze.bronze_transitionalhousing_listing`` (PK
``listing_slug``); dbt does the typing. Rows are upserted, never deleted. Progress is saved in
``data/cache/shelters/transitionalhousing_progress.json``.

Privacy: only the organization's own fields are kept (name, street, city, state, ZIP, phone, image
and description). The site's own contact email and anything a visitor wrote are never read.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn
from ingestion.shelters.womenshelters import Fetcher, StopFetching

BASE_URL = "https://www.transitionalhousing.org"
CACHE_DIR = Path("data/cache/shelters")
PROGRESS_NAME = "transitionalhousing_progress.json"
TABLE = "bronze.bronze_transitionalhousing_listing"
DEFAULT_DELAY = 10.0  # robots.txt Crawl-delay

_STATE_RE = re.compile(r"/state/([A-Za-z0-9_\-]+)/?$")
_CITY_RE = re.compile(r"/ci/([A-Za-z0-9_\-]+)/?$")
_LI_RE = re.compile(r"/li/([A-Za-z0-9_\-]+)/?$")


# --------------------------------------------------------------------------- parsing


def _links(html: str, pattern: re.Pattern[str]) -> list[str]:
    """Distinct slugs, in page order, for hrefs whose path matches ``pattern``."""
    seen: dict[str, None] = {}
    for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
        m = pattern.search(urlparse(urljoin(BASE_URL + "/", a["href"])).path)
        if m:
            seen.setdefault(m.group(1), None)
    return list(seen)


def extract_state_links(html: str) -> list[str]:
    """State slugs (``alabama``) linked from the home page."""
    return _links(html, _STATE_RE)


def extract_city_links(html: str, state_code: str | None = None) -> list[str]:
    """City slugs (``al-anniston``) on a state page; ``state_code`` keeps one state's prefix."""
    slugs = _links(html, _CITY_RE)
    if state_code:
        slugs = [s for s in slugs if s.lower().startswith(state_code.lower() + "-")]
    return slugs


def _state_code_of(city_slugs: list[str]) -> str | None:
    """``al`` from ``al-anniston``: the most common prefix on a state page's city links."""
    prefixes = [s.split("-", 1)[0] for s in city_slugs if "-" in s]
    return max(set(prefixes), key=prefixes.count) if prefixes else None


def _clean(text) -> str | None:
    if text is None:
        return None
    out = re.sub(r"[ \t]+", " ", str(text).replace("\xa0", " "))
    out = re.sub(r"\s*\n\s*", "\n", out).strip()
    return out or None


def parse_city(
    html: str, city_slug: str, page_url: str | None = None
) -> list[dict] | None:
    """The listings on a ``/ci/<city>`` page, or None when links and JSON-LD blocks don't pair up."""
    soup = BeautifulSoup(html, "lxml")
    businesses: list[dict] = []
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(tag.string or tag.get_text(), strict=False)
        except json.JSONDecodeError:
            logger.warning("{}: a JSON-LD block did not parse", city_slug)
            return None
        if isinstance(data, dict) and data.get("@type") == "LocalBusiness":
            businesses.append(data)
    slugs = [
        m.group(1)
        for m in (
            _LI_RE.search(urlparse(urljoin(BASE_URL + "/", a["href"])).path)
            for a in soup.find_all("a", href=True)
        )
        if m
    ]
    slugs = list(dict.fromkeys(slugs))
    if len(slugs) != len(businesses):
        logger.warning(
            "{}: {} listing links but {} JSON-LD blocks; skipped",
            city_slug,
            len(slugs),
            len(businesses),
        )
        return None
    url = page_url or f"{BASE_URL}/ci/{city_slug}"
    out = []
    for slug, b in zip(slugs, businesses, strict=True):
        addr = b.get("address") or {}
        out.append(
            {
                "listing_slug": slug,
                "page_url": f"{BASE_URL}/li/{slug}",
                "found_on_city_page": url,
                "name": _clean(b.get("name")),
                "street": _clean(addr.get("streetAddress")),
                "city": _clean(addr.get("addressLocality")),
                "state": _clean(addr.get("addressRegion")),
                "zip": _clean(addr.get("postalCode")),
                "phone": _clean(b.get("telephone")),
                "image_url": _clean(b.get("image")),
                "description": _clean(b.get("description")),
            }
        )
    return out


# --------------------------------------------------------------------------- progress


def load_progress(path: Path) -> dict:
    """Saved progress with every key present (a missing or damaged file starts fresh)."""
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {
        "states_done": list(data.get("states_done") or []),
        "state_cities": dict(data.get("state_cities") or {}),
        "cities_done": list(data.get("cities_done") or []),
    }


def save_progress(path: Path, progress: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(progress, indent=2))


# --------------------------------------------------------------------------- bronze

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        listing_slug   text        PRIMARY KEY,
        record         jsonb       NOT NULL,
        page_url       text        NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (listing_slug, record, page_url, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (listing_slug) DO UPDATE SET
        record = EXCLUDED.record, page_url = EXCLUDED.page_url,
        last_seen_at = EXCLUDED.last_seen_at
"""


def bronze_rows(records: list[dict], *, seen_at: datetime) -> list[tuple]:
    """One row per listing_slug (a later record wins)."""
    out: dict[str, tuple] = {}
    for r in records:
        out[r["listing_slug"]] = (
            r["listing_slug"],
            json.dumps(r, ensure_ascii=False),
            r["page_url"],
            seen_at,
            seen_at,
        )
    return list(out.values())


# --------------------------------------------------------------------------- crawling


def crawl(
    fetcher: Fetcher,
    progress: dict,
    *,
    states: list[str] | None,
    max_cities: int,
    land,
    save,
) -> dict:
    """Walk states -> cities. ``land(records)`` stores a batch; ``save()`` writes progress."""
    stats = {
        "states_seen": 0,
        "cities_fetched": 0,
        "listings": 0,
        "skipped_cities": 0,
        "limit_hit": False,
    }
    cities_done = set(progress["cities_done"])

    if states:
        state_slugs = [s.lower() for s in states]
    else:
        home = fetcher.get(BASE_URL + "/")
        state_slugs = extract_state_links(home or "")
        if not state_slugs:
            raise StopFetching("no state links on the home page; the layout changed")
    logger.info("{} states to walk", len(state_slugs))

    for state in state_slugs:
        if state in progress["states_done"]:
            continue
        stats["states_seen"] += 1
        cities = progress["state_cities"].get(state)
        if not cities:
            html = fetcher.get(f"{BASE_URL}/state/{state}")
            if html is None:
                continue
            all_links = extract_city_links(html)
            code = _state_code_of(all_links)
            cities = extract_city_links(html, code) if code else all_links
            progress["state_cities"][state] = cities
            save()
        logger.info("{}: {} cities", state, len(cities))

        state_skipped = 0
        for city in cities:
            if city in cities_done:
                continue
            if max_cities and stats["cities_fetched"] >= max_cities:
                stats["limit_hit"] = True
                save()
                return stats
            html = fetcher.get(f"{BASE_URL}/ci/{city}")
            stats["cities_fetched"] += 1
            records = parse_city(html, city) if html is not None else []
            if records is None:
                # not marked done: a later run tries it again
                stats["skipped_cities"] += 1
                state_skipped += 1
                continue
            if records:
                land(records)
                stats["listings"] += len(records)
            cities_done.add(city)
            progress["cities_done"].append(city)
            save()
        if not state_skipped:
            progress["states_done"].append(state)
        save()
        logger.info("{} done: {} listings so far", state, stats["listings"])
    return stats


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--state",
        action="append",
        help="Only this state slug, e.g. alabama (repeatable).",
    )
    parser.add_argument(
        "--max-cities",
        type=int,
        default=0,
        help="Stop after fetching this many city pages (0 = all).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help=f"Seconds between requests (default {DEFAULT_DELAY:g}, the site's Crawl-delay; never go lower).",
    )
    parser.add_argument("--restart", action="store_true", help="Ignore saved progress.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Progress folder (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Fetch and parse, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    args = parser.parse_args(argv)
    if args.delay < DEFAULT_DELAY:
        parser.error(
            f"--delay must be at least {DEFAULT_DELAY:g} (robots.txt Crawl-delay)"
        )

    import httpx

    path = args.cache_dir / PROGRESS_NAME
    progress = (
        load_progress(Path("/nonexistent")) if args.restart else load_progress(path)
    )
    seen_at = datetime.now(UTC)

    conn = cur = None
    execute_values = None
    if not args.dry_run:
        import psycopg2
        from psycopg2.extras import execute_values

        conn = psycopg2.connect(_dsn(args.dsn))
        cur = conn.cursor()
        cur.execute(CREATE_SQL)
        conn.commit()

    dry_records: list[dict] = []

    def land(records: list[dict]) -> None:
        if cur is None:
            dry_records.extend(records)
            return
        rows = bronze_rows(records, seen_at=seen_at)
        if rows:
            execute_values(cur, UPSERT_SQL, rows)
            conn.commit()

    def save() -> None:
        if not args.dry_run:
            save_progress(path, progress)

    code = 0
    stats = None
    try:
        with httpx.Client(
            timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            try:
                stats = crawl(
                    Fetcher(client, args.delay),
                    progress,
                    states=args.state,
                    max_cities=args.max_cities,
                    land=land,
                    save=save,
                )
            except StopFetching as e:
                logger.error("{}; stopping (progress saved)", e)
                save()
                code = 4
    finally:
        if conn is not None:
            conn.close()

    if args.dry_run:
        for r in dry_records:
            logger.info("{}", json.dumps(r, ensure_ascii=False))
    if stats:
        logger.success(
            "transitionalhousing.org {}: {} states, {} city pages, {} listings, {} cities skipped{}",
            "dry run, nothing written" if args.dry_run else f"landed in {TABLE}",
            stats["states_seen"],
            stats["cities_fetched"],
            stats["listings"],
            stats["skipped_cities"],
            " (limit reached)" if stats["limit_hit"] else "",
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
