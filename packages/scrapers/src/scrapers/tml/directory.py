"""Crawl the Texas Municipal League directory (https://directory.tml.org/) into ``data/cache/tml/`` (#2520).

The directory has a public profile for every TML member city (about 1,200 Texas cities) but no list of cities. Its
search needs a name, so we search every Texas county by name (from the warehouse), collect the
``/profile/city/<id>`` links, then fetch each city profile and each linked ``/profile/individual/<id>`` (an
official's city hall address and phone). The page was found through https://www.usa.gov/local-governments.

Cache layout (resumable: a page already on disk is never fetched again)::

    data/cache/tml/search/<county>.html
    data/cache/tml/city/<id>.html
    data/cache/tml/individual/<id>.html

Polite fetch (AGENTS.md "Scraping"): identifies as ``open-navigator``, one request at a time, at least 2 seconds
apart, stops on a 403, a 429 or a bot-check page. robots.txt disallows only ``/admin``. Officials only, and only the
official city hall contact the directory publishes.

Load the cache into bronze with ``python -m ingestion.tml.directory``.

Run::

    python -m scrapers.tml.directory --counties Cass
    python -m scrapers.tml.directory --limit 5 --skip-individuals
    python -m scrapers.tml.directory
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

_ROOT = Path(__file__).resolve().parents[5]
CACHE = _ROOT / "data" / "cache" / "tml"
BASE = "https://directory.tml.org"

DELAY_S = 2.5  # robots.txt sets no delay; the rule is at least 2 seconds
_CITY_RE = re.compile(r'href="/profile/city/(\d+)"')
_INDIVIDUAL_RE = re.compile(r'href="/profile/individual/(\d+)"')
_BOT_MARKERS = ("just a moment", "captcha", "cf-challenge", "access denied")


class Blocked(RuntimeError):
    """The site answered 403/429 or a bot check: stop the crawl."""


def is_bot_check(page: str) -> bool:
    low = page.lower()
    return (
        any(m in low for m in _BOT_MARKERS)
        or "TML City Officials Directory" not in page
    )


def county_search_url(county: str) -> str:
    return f"{BASE}/results?search%5Bcounty%5D={quote(county)}&search%5Btype%5D=county"


def city_ids(search_html: str) -> list[str]:
    """City profile ids in a search page, in page order, without duplicates."""
    return list(dict.fromkeys(_CITY_RE.findall(search_html)))


def individual_ids(city_html: str) -> list[str]:
    return list(dict.fromkeys(_INDIVIDUAL_RE.findall(city_html)))


def texas_counties() -> list[str]:
    """Texas county names (without the ' County' suffix) from public.jurisdictions."""
    import psycopg2
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
    dsn = os.environ["OPEN_NAVIGATOR_DATABASE_URL"]
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            "select name from public.jurisdictions "
            "where state_code = 'TX' and jurisdiction_type = 'county' order by name"
        )
        names = [r[0] for r in cur.fetchall()]
    return [re.sub(r"\s+County$", "", n).strip() for n in names]


class Crawler:
    def __init__(self, cache: Path = CACHE, delay: float = DELAY_S) -> None:
        self.cache = cache
        self.delay = delay
        self._last = 0.0
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
        )

    def close(self) -> None:
        self.client.close()

    def _get(self, url: str) -> str | None:
        wait = self._last + self.delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            r = self.client.get(url)
        except httpx.HTTPError as err:
            logger.warning("{}: {}", url, err)
            return None
        finally:
            self._last = time.monotonic()
        if r.status_code in (403, 429):
            raise Blocked(f"{r.status_code} on {url}")
        if r.status_code != 200:
            logger.warning("{} on {}: skipped", r.status_code, url)
            return None
        if is_bot_check(r.text):
            raise Blocked(f"bot check on {url}")
        return r.text

    def page(self, kind: str, key: str, url: str) -> str | None:
        """Cached page text, fetching it first when it is not on disk."""
        path = self.cache / kind / f"{key}.html"
        if path.exists():
            return path.read_text(encoding="utf-8")
        text = self._get(url)
        if text is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return text

    def crawl(
        self,
        counties: list[str],
        limit: int | None = None,
        skip_individuals: bool = False,
    ) -> dict[str, int]:
        seen_cities: set[str] = set()
        n_ind = 0
        for county in counties:
            html = self.page(
                "search", county.replace(" ", "_"), county_search_url(county)
            )
            if html is None:
                continue
            ids = [c for c in city_ids(html) if c not in seen_cities]
            logger.info("{} County: {} cities", county, len(ids))
            for cid in ids:
                if limit is not None and len(seen_cities) >= limit:
                    return {"cities": len(seen_cities), "individuals": n_ind}
                seen_cities.add(cid)
                city = self.page("city", cid, f"{BASE}/profile/city/{cid}")
                if city is None or skip_individuals:
                    continue
                for iid in individual_ids(city):
                    if self.page("individual", iid, f"{BASE}/profile/individual/{iid}"):
                        n_ind += 1
        return {"cities": len(seen_cities), "individuals": n_ind}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--counties", nargs="+", help="County names (default: all Texas counties)"
    )
    ap.add_argument("--limit", type=int, help="Stop after this many cities")
    ap.add_argument(
        "--skip-individuals", action="store_true", help="Skip individual pages"
    )
    ap.add_argument("--cache", type=Path, default=CACHE)
    args = ap.parse_args(argv)
    counties = args.counties or texas_counties()
    logger.info("Searching {} counties", len(counties))
    crawler = Crawler(args.cache)
    try:
        stats = crawler.crawl(counties, args.limit, args.skip_individuals)
    except Blocked as err:
        logger.error("Stopping: {} (AGENTS.md scraping rules)", err)
        return 1
    finally:
        crawler.close()
    logger.success("Crawled {cities} cities, {individuals} individual pages", **stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
