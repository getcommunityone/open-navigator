"""Alabama Secretary of State "County Official Lookup" reader (#2538, Phase 2).

Source: https://www.sos.alabama.gov/city-county-lookup (Alabama Secretary of State, public record). Pages read:

* ``/city-county-lookup/{probate-judges,circuit-clerk,bor,absentee-election-manager}``: one page each, every
  county's office (title, officeholder, physical and mailing address, county, phone).
* ``/city-county-lookup/counties`` lists the county slugs; each county page lists all of that county's offices
  (adds Sheriff). The ``cities`` pages repeat their county's offices, so they are not fetched.

Politeness: ``open-navigator`` User-Agent, robots.txt honoured, one request at a time, 2 s apart, stops on
403/429. HTML is cached under ``data/cache/al_sos/`` so re-runs do not refetch. These are official office
addresses (courthouses), not private persons.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup, Tag
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

BASE = "https://www.sos.alabama.gov"
LOOKUP = f"{BASE}/city-county-lookup"
AGGREGATE_PAGES = (
    "probate-judges",
    "circuit-clerk",
    "bor",
    "absentee-election-manager",
)

MIN_INTERVAL_S = 2.0
CACHE_DIR = Path(__file__).resolve().parents[5] / "data" / "cache" / "al_sos"
_SLUG_RE = re.compile(r"^/city-county-lookup/([a-z0-9-]+)$")
_NON_COUNTY = {*AGGREGATE_PAGES, "counties", "cities"}


def _txt(el: Tag | None) -> str:
    return " ".join(el.get_text(" ").split()) if el else ""


def _address_after(block: Tag, label: str) -> str:
    for lab in block.select("p.label"):
        if _txt(lab).rstrip(":").strip().lower() == label.lower():
            nxt = lab.find_next_sibling("p", class_="address")
            return _txt(nxt)
    return ""


def parse_entries(html: str, page: str) -> list[dict]:
    """Every ``official-info`` block on a lookup page as a flat dict."""
    soup = BeautifulSoup(html, "lxml")
    out: list[dict] = []
    for block in soup.select("div.official-info"):
        title = name = county = ""
        office = block.select_one("div.office-name")
        if office:  # county page layout
            h3 = [_txt(h) for h in office.find_all("h3")]
            title = h3[0] if h3 else ""
            name = h3[1] if len(h3) > 1 else ""
            county = _address_after(block, "County")
        else:  # aggregate layout: "County:" heading, office label then officeholder
            for div in block.select("div.physical-address"):
                h = div.find_all("h3")
                if len(h) >= 2 and _txt(h[0]).rstrip(":").lower() == "county":
                    county = _txt(h[1])
                    continue
                lab = div.select_one("p.label")
                if lab and not _txt(lab).endswith(":") and not title:
                    title = _txt(lab)
                    name = _txt(lab.find_next_sibling("p", class_="address"))
        phone = next((_txt(p) for p in block.select("p.number") if _txt(p)), "")
        site = block.select_one("a[href^=http]")
        if not title:
            continue
        out.append(
            {
                "page": page,
                "office_title": title,
                "name": name or None,
                "physical_address": _address_after(block, "Physical Address") or None,
                "mailing_address": _address_after(block, "Mailing Address") or None,
                "county": county or None,
                "city": None,
                "phone": phone or None,
                "website_url": site["href"] if site else None,
            }
        )
    return out


def parse_county_slugs(html: str) -> list[str]:
    """County page slugs from the ``/counties`` index, in page order."""
    soup = BeautifulSoup(html, "lxml")
    slugs: list[str] = []
    for a in soup.select("div.county a[href]"):
        m = _SLUG_RE.match(a["href"])
        if m and m.group(1) not in _NON_COUNTY and m.group(1) not in slugs:
            slugs.append(m.group(1))
    return slugs


class PoliteFetcher:
    """Sequential GET with robots.txt, a 2 s gap, and a disk cache."""

    def __init__(
        self,
        cache_dir: Path = CACHE_DIR,
        refresh: bool = False,
        min_interval: float = MIN_INTERVAL_S,
    ):
        self.cache_dir = cache_dir
        self.refresh = refresh
        self.min_interval = min_interval
        self._last = 0.0
        self.client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
        )
        self._rp = RobotFileParser()
        self._rp.parse(self._get_text(f"{BASE}/robots.txt").splitlines())

    def _get_text(self, url: str) -> str:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        for attempt in range(3):
            try:
                r = self.client.get(url)
                break
            except httpx.TransportError:
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))
        if r.status_code in (403, 429):
            raise RuntimeError(
                f"{r.status_code} from {url}: stopping (AGENTS.md scraping rules)"
            )
        r.raise_for_status()
        return r.text

    def get(self, slug: str) -> str:
        cache = self.cache_dir / f"{slug or 'index'}.html"
        if cache.exists() and not self.refresh:
            return cache.read_text()
        url = f"{LOOKUP}/{slug}" if slug else LOOKUP
        if not self._rp.can_fetch("open-navigator", url):
            raise RuntimeError(f"robots.txt disallows {url}")
        html = self._get_text(url)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(html)
        return html

    def close(self) -> None:
        self.client.close()


def fetch_entries(cache_dir: Path = CACHE_DIR, refresh: bool = False) -> list[dict]:
    """All offices: the four aggregate pages plus every county page, de-duplicated."""
    f = PoliteFetcher(cache_dir, refresh)
    entries: list[dict] = []
    try:
        for page in AGGREGATE_PAGES:
            rows = parse_entries(f.get(page), page)
            logger.info("{}: {} offices", page, len(rows))
            entries += [{**r, "source_url": f"{LOOKUP}/{page}"} for r in rows]
        slugs = parse_county_slugs(f.get("counties"))
        logger.info("{} county pages", len(slugs))
        for slug in slugs:
            rows = parse_entries(f.get(slug), "county")
            entries += [{**r, "source_url": urljoin(LOOKUP + "/", slug)} for r in rows]
    finally:
        f.close()
    return entries
