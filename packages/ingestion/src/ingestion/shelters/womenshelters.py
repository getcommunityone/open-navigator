"""Land womenshelters.org listings in bronze (#2288).

    python -m ingestion.shelters.womenshelters                          # every state, resuming
    python -m ingestion.shelters.womenshelters --state alabama          # one state (repeatable)
    python -m ingestion.shelters.womenshelters --state alabama --max-listings 5 --dry-run
    python -m ingestion.shelters.womenshelters --restart                # forget saved progress
    python -m ingestion.shelters.womenshelters --dsn URL                # write somewhere other than the local warehouse

The site has no JSON endpoint, so this crawls its public pages: home -> ``/sta/<state>`` ->
``/cit/<st>-<city>`` -> ``/det/<slug>``. robots.txt allows these paths (checked 2026-12-07; it
disallows ``/cgi-bin/``, ``/tmp/``, ``/member/``, ``/welcome.html``, ``/templates/cocomonio/``) and
no terms page forbids automated collection. One request every ``--delay`` seconds, identified as
``open-navigator``. A 403 or 429 stops the run (progress saved); a network error is retried once
after a pause. There is no proxy or home-line fallback.

Each listing page lands as one raw JSONB record keyed by the site's own ``listing_id`` in
``bronze.bronze_womenshelters_listing``; dbt does the typing. Rows are upserted, never deleted.
Progress (finished states and cities, landed slugs) is saved in
``data/cache/shelters/womenshelters_progress.json``.

Privacy: only the organization's own listing fields are kept (name, address, phone, website,
its own email and social links, description). The "Community Questionnaire" answers, the visitor
comments, and the comment-form fields (``user_id``, author, email) are written by site visitors
and are never read. The site shows each street address only as an image, which keeps it from being
copied. We respect that: the image is not read or decoded, and street stays null. Most listings are
domestic violence shelters, whose locations we withhold anyway. City, state, ZIP and phone are kept.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

BASE_URL = "https://www.womenshelters.org"
CACHE_DIR = Path("data/cache/shelters")
PROGRESS_NAME = "womenshelters_progress.json"
TABLE = "bronze.bronze_womenshelters_listing"

_STATE_RE = re.compile(r"/sta/([A-Za-z0-9_\-]+)/?$")
_CITY_RE = re.compile(r"/cit/([A-Za-z0-9_\-]+)/?$")
_DET_RE = re.compile(r"/det/([A-Za-z0-9_\-]+)/?$")
_CITY_LINE_RE = re.compile(
    r"^(?P<city>.+?),\s*(?P<state>[A-Z]{2})\s*-\s*(?P<zip>\d{5}(?:-\d{4})?)\s*$"
)
_COORD_RES = (
    re.compile(
        r"""data-lat(?:itude)?=["'](-?\d+\.\d+)["'][^>]*data-(?:lng|lon|long|longitude)=["'](-?\d+\.\d+)["']""",
        re.IGNORECASE,
    ),
    re.compile(
        r"""\blat(?:itude)?["']?\s*[:=]\s*["']?(-?\d{1,3}\.\d+)["']?\s*,\s*["']?(?:lng|lon|long|longitude)["']?\s*[:=]\s*["']?(-?\d{1,3}\.\d+)""",
        re.IGNORECASE,
    ),
    re.compile(
        r"""\bmaps/(?:embed|search)[^"']*?[?&](?:q|center)=(-?\d{1,3}\.\d+),\s*(-?\d{1,3}\.\d+)""",
        re.IGNORECASE,
    ),
)
_SOCIAL_HOSTS = (
    "facebook.com",
    "twitter.com",
    "x.com",
    "instagram.com",
    "youtube.com",
    "linkedin.com",
    "tiktok.com",
)


class StopFetching(RuntimeError):
    """The site said stop (403/429) or kept failing; progress is saved."""


# --------------------------------------------------------------------------- parsing


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _links(html: str, pattern: re.Pattern[str]) -> list[str]:
    """Distinct slugs, in page order, for hrefs whose path matches ``pattern``."""
    seen: dict[str, None] = {}
    for a in _soup(html).find_all("a", href=True):
        path = urlparse(urljoin(BASE_URL + "/", a["href"])).path
        m = pattern.search(path)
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
        prefix = state_code.lower() + "-"
        slugs = [s for s in slugs if s.lower().startswith(prefix)]
    return slugs


def extract_listing_links(html: str) -> list[str]:
    """Listing slugs (``2nd_chance_inc``) on a city page, each once."""
    return _links(html, _DET_RE)


def _clean(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _text_with_breaks(node) -> str:
    for br in node.find_all("br"):
        br.replace_with("\n")
    return _clean(node.get_text())


def _coords(html: str) -> tuple[str | None, str | None]:
    for rx in _COORD_RES:
        m = rx.search(html)
        if m:
            return m.group(1), m.group(2)
    return None, None


def parse_listing(html: str, slug: str, page_url: str | None = None) -> dict:
    """What a ``/det/<slug>`` page says about the organization. Raw strings; dbt types them."""
    soup = _soup(html)
    url = page_url or f"{BASE_URL}/det/{slug}"

    listing_id = None
    inp = soup.find("input", attrs={"name": "listing_id"})
    if inp and str(inp.get("value", "")).strip().isdigit():
        listing_id = int(inp["value"])

    rec: dict = {
        "listing_id": listing_id,
        "slug": slug,
        "page_url": url,
        "name": None,
        "street": None,
        "city": None,
        "state": None,
        "zip": None,
        "phone": None,
        "fax": None,
        "website": None,
        "email": None,
        "social_links": [],
        "description": None,
        "services_text": None,
        "meta_description": None,
        "latitude": None,
        "longitude": None,
        "image_url": None,
    }

    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        rec["meta_description"] = _clean(meta["content"])

    # Contact box (left column): the first widget titled "Contact".
    contact = None
    for w in soup.find_all("section", class_="widget-text"):
        title = w.find(class_="widget-title")
        if title and title.get_text(strip=True).lower() == "contact":
            contact = w
            break
    if contact is not None:
        for div in contact.find_all("div"):
            m = _CITY_LINE_RE.match(_clean(div.get_text()))
            if m:
                rec["city"], rec["state"], rec["zip"] = m["city"], m["state"], m["zip"]
                break
        tel = contact.find("a", href=re.compile(r"^tel:", re.IGNORECASE))
        if tel:
            rec["phone"] = _clean(tel.get_text()) or None
        fax = re.search(
            r"Fax(?: Number)?:\s*([0-9()+.\- x]{7,})", contact.get_text(" ")
        )
        if fax:
            rec["fax"] = fax.group(1).strip()

    # Follow box: website, the organization's own email, social pages.
    for w in soup.find_all("section", class_="widget-follow"):
        for a in w.find_all("a", href=True):
            href = a["href"].strip()
            icon = " ".join(
                i.get("class", []) and " ".join(i["class"]) for i in a.find_all("i")
            )
            if href.lower().startswith("mailto:"):
                rec["email"] = href[7:].split("?")[0].strip() or None
            elif "fa-globe" in icon or a.get_text(strip=True).lower() == "website":
                rec["website"] = href
            elif any(h in href.lower() for h in _SOCIAL_HOSTS):
                rec["social_links"].append(href)

    # Main column: the organization's name and its own description.
    for wrapper in soup.find_all(class_="wpb_wrapper"):
        p = wrapper.find("p")
        if p is None:
            continue
        title = wrapper.find_previous(class_="widget-title")
        rec["name"] = _clean(title.get_text()) if title else None
        text = _text_with_breaks(p)
        rec["description"] = text or None
        if text:
            _head, sep, tail = text.partition("Shelter Services:")
            rec["services_text"] = _clean(tail) if sep else None
        im = wrapper.find("img", src=re.compile(r"/gallery/"))
        rec["image_url"] = im["src"] if im else None
        break
    if not rec["name"]:
        t = soup.find("title")
        rec["name"] = _clean(t.get_text()) if t else None

    rec["latitude"], rec["longitude"] = _coords(html)
    return rec


# --------------------------------------------------------------------------- progress


def _progress_path(cache_dir: Path) -> Path:
    return cache_dir / PROGRESS_NAME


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
        "landed": list(data.get("landed") or []),
    }


def save_progress(path: Path, progress: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(progress, indent=2))


# --------------------------------------------------------------------------- bronze

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        listing_id     integer     PRIMARY KEY,
        slug           text        NOT NULL,
        record         jsonb       NOT NULL,
        page_url       text        NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (listing_id, slug, record, page_url, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (listing_id) DO UPDATE SET
        slug = EXCLUDED.slug, record = EXCLUDED.record,
        page_url = EXCLUDED.page_url, last_seen_at = EXCLUDED.last_seen_at
"""


def bronze_rows(records: list[dict], *, seen_at: datetime) -> list[tuple]:
    """One row per listing_id (a later record wins); records without an id are dropped."""
    out: dict[int, tuple] = {}
    for r in records:
        lid = r.get("listing_id")
        if lid is None:
            logger.warning("{}: no listing_id on the page; skipped", r.get("slug"))
            continue
        out[int(lid)] = (
            int(lid),
            r["slug"],
            json.dumps(r, ensure_ascii=False),
            r["page_url"],
            seen_at,
            seen_at,
        )
    return list(out.values())


# --------------------------------------------------------------------------- crawling


class Fetcher:
    """One request per ``delay`` seconds; 403/429 stop the run; a network error retries once."""

    def __init__(self, client, delay: float, pause: float | None = None) -> None:
        self.client = client
        self.delay = delay
        self.pause = pause if pause is not None else max(30.0, delay * 10)
        self._last = 0.0

    def _wait(self) -> None:
        gap = self.delay - (time.monotonic() - self._last)
        if gap > 0:
            time.sleep(gap)
        self._last = time.monotonic()

    def get(self, url: str) -> str | None:
        """Page HTML, or None for a 404 (the page is gone, not a reason to stop)."""
        import httpx

        for attempt in (1, 2):
            self._wait()
            try:
                resp = self.client.get(url)
            except httpx.HTTPError as e:
                if attempt == 2:
                    raise StopFetching(f"{url}: {e}") from e
                logger.warning(
                    "{}: {}; retrying once after {:.0f}s", url, e, self.pause
                )
                time.sleep(self.pause)
                continue
            if resp.status_code in (403, 429):
                raise StopFetching(
                    f"HTTP {resp.status_code} from {url}; stopping (back off, don't retry harder)"
                )
            if resp.status_code == 404:
                logger.warning("{}: 404; skipped", url)
                return None
            if resp.status_code >= 400:
                raise StopFetching(f"HTTP {resp.status_code} from {url}")
            return resp.text
        raise AssertionError("unreachable")


def _state_code_of(city_slugs: list[str]) -> str | None:
    """``al`` from ``al-anniston``: the most common prefix on a state page's city links."""
    prefixes = [s.split("-", 1)[0] for s in city_slugs if "-" in s]
    return max(set(prefixes), key=prefixes.count) if prefixes else None


def crawl(
    fetcher: Fetcher,
    progress: dict,
    *,
    states: list[str] | None,
    max_listings: int,
    land,
    save,
) -> dict:
    """Walk states -> cities -> listings. ``land(records)`` stores a batch; ``save()`` writes progress.

    Returns counts: states_seen, cities_seen, listings_fetched. Stops early at ``max_listings``.
    """
    stats = {
        "states_seen": 0,
        "cities_seen": 0,
        "listings_fetched": 0,
        "limit_hit": False,
    }
    landed = set(progress["landed"])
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
            html = fetcher.get(f"{BASE_URL}/sta/{state}")
            if html is None:
                continue
            all_links = extract_city_links(html)
            code = _state_code_of(all_links)
            cities = extract_city_links(html, code) if code else all_links
            progress["state_cities"][state] = cities
            save()
        logger.info("{}: {} cities", state, len(cities))

        for city in cities:
            stats["cities_seen"] += 1
            if city in cities_done:
                continue
            html = fetcher.get(f"{BASE_URL}/cit/{city}")
            if html is None:
                cities_done.add(city)
                progress["cities_done"].append(city)
                save()
                continue
            batch: list[dict] = []
            for slug in extract_listing_links(html):
                if slug in landed:
                    continue
                if max_listings and stats["listings_fetched"] >= max_listings:
                    stats["limit_hit"] = True
                    break
                page = fetcher.get(f"{BASE_URL}/det/{slug}")
                stats["listings_fetched"] += 1
                if page is None:
                    continue
                rec = parse_listing(page, slug)
                rec["found_on_city_page"] = f"{BASE_URL}/cit/{city}"
                batch.append(rec)
            if batch:
                land(batch)
                for r in batch:
                    if r.get("listing_id") is not None:
                        landed.add(r["slug"])
                        progress["landed"].append(r["slug"])
            if stats["limit_hit"]:
                save()
                return stats
            cities_done.add(city)
            progress["cities_done"].append(city)
            save()
            logger.info("{}: {} listings so far", city, stats["listings_fetched"])
        progress["states_done"].append(state)
        save()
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
        "--max-listings",
        type=int,
        default=0,
        help="Stop after fetching this many listing pages (0 = all).",
    )
    parser.add_argument(
        "--delay", type=float, default=2.0, help="Seconds between requests (default 2)."
    )
    parser.add_argument("--restart", action="store_true", help="Ignore saved progress.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Progress file folder (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and parse, write nothing (database or progress).",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    import httpx

    path = _progress_path(args.cache_dir)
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
    try:
        with httpx.Client(
            timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            fetcher = Fetcher(client, args.delay)
            try:
                stats = crawl(
                    fetcher,
                    progress,
                    states=args.state,
                    max_listings=args.max_listings,
                    land=land,
                    save=save,
                )
            except StopFetching as e:
                logger.error("{}; stopping (progress saved)", e)
                save()
                code = 4
                stats = None
    finally:
        if conn is not None:
            conn.close()

    if args.dry_run:
        for r in dry_records:
            logger.info("{}", json.dumps(r, ensure_ascii=False))
    if stats:
        logger.success(
            "womenshelters.org {}: {} states, {} cities, {} listing pages fetched{}",
            "dry run, nothing written" if args.dry_run else f"landed in {TABLE}",
            stats["states_seen"],
            stats["cities_seen"],
            stats["listings_fetched"],
            " (limit reached)" if stats["limit_hit"] else "",
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
