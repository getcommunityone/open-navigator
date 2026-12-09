"""Local-government website links from other official lists, for states the directory crawl can't read (#2739).

The USAGov-linked directory crawl (#2538) gets nothing from some states: the site refuses us, shows a bot check, or the
seed link is dead. These are other official lists of the same governments with their website URLs. Rows go to
``bronze.bronze_state_directory_link`` (the crawl's contract), so ``int_state_directory_jurisdiction_url`` matches them
with no change.

Sources (checked readable 2026-12-09: no login, no bot check):

- NY: NYS Locality Hierarchy with Websites, data.ny.gov ``55k6-h6qq`` (CSV, one row per city, town and village).
- MN: State of Minnesota portal, city, township and county websites, special districts and local government
  associations (HTML lists; associations are not governments and match no jurisdiction).
- ND: State of North Dakota, city website list (HTML list).

Fetching follows AGENTS.md "Scraping": identifies as ``open-navigator``, one request at a time, at least 2 seconds
apart, stops on 403, 429 or a bot check. Raw files are cached in ``data/cache/state_directories_alt/``.

Run::

    python -m ingestion.state_directories.alt_sources --dry-run
    python -m ingestion.state_directories.alt_sources --states NY
"""

from __future__ import annotations

import argparse
import csv
import io
import time
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx
from dotenv import load_dotenv
from loguru import logger
from scrapers.state_directories.crawl import ROOT, is_bot_check
from scrapers.state_directories.parse import host_of

from ingestion.state_directories.links import DDL, page_rows, upsert

CACHE = ROOT / "data" / "cache" / "state_directories_alt"
MIN_INTERVAL_S = 2.0


@dataclass(frozen=True)
class Source:
    state: str
    url: str
    kind: str  # "ny_csv" | "html"
    cache_name: str


SOURCES: tuple[Source, ...] = (
    Source("NY", "https://data.ny.gov/api/views/55k6-h6qq/rows.csv?accessType=DOWNLOAD", "ny_csv", "ny_locality.csv"),
    Source("MN", "https://mn.gov/portal/som/government/local/cities/", "html", "mn_cities.html"),
    Source("MN", "https://mn.gov/portal/som/government/local/townships/", "html", "mn_townships.html"),
    Source("ND", "https://www.nd.gov/government/city-government/city-website-list", "html", "nd_cities.html"),
    # #2751: the rest of the MN portal's local government pages (owner saved copies to the cache, 2026-12-09).
    Source("MN", "https://mn.gov/portal/government/local/counties/", "html", "mn_counties.html"),
    Source("MN", "https://mn.gov/portal/government/local/special/", "html", "mn_special.html"),
    Source("MN", "https://mn.gov/portal/government/local/associations/", "html", "mn_associations.html"),
)

NY_TYPES = {"City": "City of", "Town": "Town of", "Village": "Village of"}


def ny_rows(text: str, page_url: str, fetched_at: datetime) -> list[dict]:
    """One row per NY city, town or village with a website. Anchor text is "Town of X" so the matcher's kind hint and
    name key work as they do for crawled directory links."""
    out: dict[str, dict] = {}
    for r in csv.DictReader(io.StringIO(text)):
        url = (r.get("Website") or "").strip()
        prefix = NY_TYPES.get((r.get("Type") or "").strip())
        name = (r.get("Municipality") or "").strip()
        if not url or not prefix or not name:
            continue
        if not url.lower().startswith(("http://", "https://")):
            url = "http://" + url
        out[url] = {
            "state_code": "NY",
            "page_url": page_url,
            "link_url": url,
            "anchor_text": f"{prefix} {name}",
            "link_host": host_of(url),
            "fetched_at": fetched_at,
            # #2747: GNIS id = our ansicode; the match uses it, since a NY town and village often share a name.
            "source_gnis_id": (r.get("GNIS ID") or "").strip().lstrip("0") or None,
        }
    return list(out.values())


class PoliteGet:
    def __init__(self, client: httpx.Client):
        self.client = client
        self._last = 0.0

    def __call__(self, url: str) -> str | None:
        wait = self._last + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            resp = self.client.get(url)
        except httpx.HTTPError as exc:
            logger.warning("{}: {}", url, type(exc).__name__)
            return None
        finally:
            self._last = time.monotonic()
        if resp.status_code in (403, 429) or is_bot_check(resp.text):
            logger.warning("{}: {} or bot check; stopping this source (AGENTS.md)", url, resp.status_code)
            return None
        if resp.status_code != 200:
            logger.warning("{}: HTTP {}", url, resp.status_code)
            return None
        return resp.text


def source_rows(src: Source, text: str, fetched_at: datetime) -> list[dict]:
    if src.kind == "ny_csv":
        return ny_rows(text, src.url, fetched_at)
    return [{**r, "source_gnis_id": None} for r in page_rows(src.state, src.url, text, fetched_at)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+")
    ap.add_argument("--refresh", action="store_true", help="re-download even when a cached copy exists")
    ap.add_argument("--dry-run", action="store_true", help="fetch and parse, write nothing to the database")
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    from core_lib.http import honest_user_agent

    states = {s.upper() for s in args.states} if args.states else None
    CACHE.mkdir(parents=True, exist_ok=True)
    get = PoliteGet(httpx.Client(headers={"User-Agent": honest_user_agent()}, timeout=30, follow_redirects=True))
    rows: list[dict] = []
    for src in SOURCES:
        if states and src.state not in states:
            continue
        path = CACHE / src.cache_name
        if path.exists() and not args.refresh:
            text = path.read_text(errors="replace")
            fetched_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
        else:
            text = get(src.url)
            if text is None:
                continue
            path.write_text(text)
            fetched_at = datetime.now(UTC)
        got = source_rows(src, text, fetched_at)
        logger.info("{} {}: {:,} links", src.state, src.url, len(got))
        rows.extend(got)
    if args.dry_run:
        logger.success("Parsed {:,} links (dry run)", len(rows))
        return 0
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()
        n = upsert(conn, rows)
    finally:
        conn.close()
    logger.success("Upserted {:,} links", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
