"""Texas city officials from the Texas Municipal League directory -> ``bronze.bronze_league_official`` (#2775).

https://members.tml.org/online/directories/tml_directory.aspx is a public iMIS directory (no login) of about 21,000
city officials and staff, 500 a page: title, name and city, each linked to the official's TML directory record (``profile_id``). Officials and
staff acting in their role are public (AGENTS.md, Privacy): only the name, title and city are stored, nothing
personal. The city profile pages load their data by JavaScript, so websites and office contacts aren't read here.

Polite (AGENTS.md, Scraping): ``open-navigator`` with a contact, one request at a time at least 3 seconds apart, every
page cached under ``data/cache/leagueofcities/TX/tml_pages/``; stop on 403, 429 or a bot check. robots.txt on
members.tml.org disallows only iMIS internals; the owner checked the terms (2026-12-09). Paging is the grid's own
"Next Page" form post.

    python -m ingestion.leagueofcities.tml_tx [--dry-run]
"""

from __future__ import annotations

import argparse
import html as htmllib
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from loguru import logger

ROOT = Path(__file__).resolve().parents[5]
CACHE = ROOT / "data" / "cache" / "leagueofcities" / "TX" / "tml_pages"
URL = "https://members.tml.org/online/directories/tml_directory.aspx"
PROFILE = "https://members.tml.org/Online/Directories/TML_Directory_Profile_Display.aspx?ID={}"
MIN_INTERVAL_S = 3.0
MAX_PAGES = 200
BOT_MARKERS = (
    "just a moment",
    "cf-challenge",
    "g-recaptcha",
    "hcaptcha",
    "verify you are human",
    "one moment, please",
)
TABLE = "bronze.bronze_league_official"
SOURCE = "tml"

DDL = [
    "create schema if not exists bronze",
    # first loaded as city_key; the TML id identifies the official's directory record, not the city
    f"""do $$ begin
        if exists (select 1 from information_schema.columns where table_schema = 'bronze'
                   and table_name = 'bronze_league_official' and column_name = 'city_key') then
            alter table {TABLE} rename column city_key to profile_id;
        end if;
    end $$""",
    f"""create table if not exists {TABLE} (
        source text not null,
        profile_id text not null,
        full_name text not null,
        title text not null,
        state_code text not null,
        municipality_name text,
        email text,
        phone text,
        source_url text,
        fetched_at timestamptz not null,
        primary key (source, profile_id, full_name, title)
    )""",
]

_ROW = re.compile(
    r"""<tr class="rg(?:Row|AltRow)"[^>]*>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*<td>\s*<a title="([^"]*)"\s+"""
    r"""href="[^"]*ID=(\d+)\"""",
    re.DOTALL | re.IGNORECASE,
)


def _text(fragment: str) -> str:
    return re.sub(
        r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))
    ).strip()


def parse_rows(page: str) -> list[dict]:
    """One dict per grid row: title, full_name, municipality_name, profile_id."""
    return [
        {
            "title": _text(t),
            "full_name": _text(n),
            "municipality_name": _text(c),
            "profile_id": cid,
        }
        for t, n, c, cid in _ROW.findall(page)
        if _text(n) and _text(t)
    ]


def total_pages(page: str) -> int | None:
    m = re.search(
        r"([\d,]+)\s*</strong>\s*items in\s*<strong>\s*(\d+)\s*</strong>\s*pages",
        page,
        re.IGNORECASE,
    )
    if not m:
        m = re.search(
            r"([\d,]+)\D{1,40}items in\D{1,40}(\d+)\D{1,20}pages", page, re.IGNORECASE
        )
    return int(m.group(2)) if m else None


def next_button(page: str) -> str | None:
    """Name of the grid's "Next Page" submit button; its control number changes as the pager grows."""
    m = re.search(
        r'<input[^>]*name="([^"]+)"[^>]*title="Next Page"', page, re.IGNORECASE
    )
    return htmllib.unescape(m.group(1)) if m else None


def form_fields(page: str) -> dict[str, str]:
    """Hidden and text inputs of the ASP.NET form, to post the page back."""
    out: dict[str, str] = {}
    for tag in re.findall(r"<input[^>]*>", page, re.IGNORECASE):
        kind = re.search(r'type="([^"]+)"', tag, re.IGNORECASE)
        name = re.search(r'name="([^"]+)"', tag, re.IGNORECASE)
        value = re.search(r'value="([^"]*)"', tag, re.IGNORECASE)
        if name and (not kind or kind.group(1).lower() in ("hidden", "text")):
            out[htmllib.unescape(name.group(1))] = (
                htmllib.unescape(value.group(1)) if value else ""
            )
    return out


class Polite:
    def __init__(self) -> None:
        from core_lib.http import honest_user_agent

        self.client = httpx.Client(
            headers={"User-Agent": honest_user_agent()},
            timeout=60,
            follow_redirects=True,
        )
        self._last = 0.0

    def request(self, method: str, data: dict | None = None) -> str:
        for attempt in range(3):
            wait = self._last + MIN_INTERVAL_S - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                resp = self.client.request(method, URL, data=data)
            except httpx.TransportError as exc:
                logger.warning(
                    "{}; retrying in {}s", type(exc).__name__, 15 * (attempt + 1)
                )
                time.sleep(15 * (attempt + 1))
                continue
            finally:
                self._last = time.monotonic()
            if resp.status_code in (403, 429) or any(
                m in resp.text[:5000].lower() for m in BOT_MARKERS
            ):
                raise RuntimeError(
                    f"HTTP {resp.status_code} or bot check; stopping (AGENTS.md)"
                )
            resp.raise_for_status()
            return resp.text
        raise RuntimeError("no response after 3 tries; stopping")


def crawl() -> list[dict]:
    """Every page of the grid, in order; each page is cached as it arrives."""
    CACHE.mkdir(parents=True, exist_ok=True)
    p = Polite()
    page = p.request("GET")
    pages = total_pages(page)
    logger.info("TML directory: {} pages", pages or "unknown")
    rows: list[dict] = []
    seen_first: set[tuple] = set()
    for n in range(1, MAX_PAGES + 1):
        (CACHE / f"page_{n:03d}.html").write_text(page)
        got = parse_rows(page)
        if not got:
            break
        first = (got[0]["profile_id"], got[0]["full_name"], got[0]["title"])
        if first in seen_first:  # the grid stopped moving: last page
            break
        seen_first.add(first)
        rows.extend(got)
        if pages and n >= pages:
            break
        button = next_button(page)
        if not button:
            break
        fields = form_fields(page)
        fields.update({"__EVENTTARGET": "", "__EVENTARGUMENT": "", button: " "})
        page = p.request("POST", fields)
        if n % 10 == 0:
            logger.info("page {}: {:,} rows so far", n, len(rows))
    return rows


def load(rows: list[dict]) -> int:
    from psycopg2.extras import execute_values

    from ingestion.pgutil import get_engine

    now = datetime.now(UTC)
    uniq = {}
    for r in rows:
        uniq[(r["profile_id"], r["full_name"], r["title"])] = r
    values = [
        (
            SOURCE,
            r["profile_id"],
            r["full_name"],
            r["title"],
            "TX",
            r["municipality_name"],
            None,
            None,
            PROFILE.format(r["profile_id"]),
            now,
        )
        for r in uniq.values()
    ]
    conn = get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
            execute_values(
                cur,
                f"insert into {TABLE} (source, profile_id, full_name, title, state_code, municipality_name, email, phone, "
                "source_url, fetched_at) values %s on conflict (source, profile_id, full_name, title) do update set "
                "municipality_name = excluded.municipality_name, source_url = excluded.source_url, "
                "fetched_at = excluded.fetched_at",
                values,
            )
        conn.commit()
    finally:
        conn.close()
    return len(values)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="crawl and parse, write nothing to the warehouse",
    )
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    rows = crawl()
    cities = len({r["municipality_name"] for r in rows})
    logger.info("{:,} rows across {:,} cities", len(rows), cities)
    if not args.dry_run:
        logger.success("{:,} officials loaded into {}", load(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
