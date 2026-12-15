"""Index USAGov's state and local government directory pages into bronze (#2519).

Source: https://www.usa.gov/local-governments and its sibling directory pages ("State and local governments" menu),
published by USAGov (U.S. General Services Administration). U.S. government work, public domain. Each page lists one
link per state (for example ``Texas (TX)`` -> https://directory.tml.org/), which is where we start each state's crawl.

One bronze row per (USAGov page, outbound link), upserted on that key, so re-runs refresh in place and nothing is
dropped:

* ``bronze.bronze_usagov_directory_link`` (PK ``page_slug, link_url``)

Polite fetch: identifies as ``open-navigator``, honours usa.gov robots.txt ``Crawl-delay: 10`` (one request every
10 seconds), stops on 403/429.

Run::

    python -m ingestion.usagov.directories --dry-run
    python -m ingestion.usagov.directories
    python -m ingestion.usagov.directories --pages local-governments
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from dotenv import load_dotenv
from loguru import logger

_ROOT = Path(__file__).resolve().parents[5]
BASE = "https://www.usa.gov"
TABLE = "bronze.bronze_usagov_directory_link"

CRAWL_DELAY_S = 10.0  # usa.gov robots.txt

# The "State and local governments" menu on usa.gov (checked 2026-12-08).
PAGES: tuple[str, ...] = (
    "local-governments",
    "state-governments",
    "state-governor",
    "elected-officials",
    "state-election-office",
    "state-motor-vehicle-services",
    "state-consumer",
    "state-social-services",
    "state-attorney-general",
    "state-corrections",
    "state-health",
    "state-emergency-management",
)

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {TABLE} (
        page_slug text not null,
        page_url text not null,
        page_title text,
        link_text text,
        link_url text not null,
        state_code char(2),
        state text,
        fetched_at timestamptz not null,
        primary key (page_slug, link_url)
    )""",
]

_MAIN_RE = re.compile(r"<main\b.*?</main>", re.DOTALL | re.IGNORECASE)
_TITLE_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.DOTALL | re.IGNORECASE)
_A_RE = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.DOTALL | re.IGNORECASE)
_ATTR_RE = re.compile(r'(\w[\w-]*)\s*=\s*"([^"]*)"')
_TAG_RE = re.compile(r"<[^>]+>")
_STATE_TEXT_RE = re.compile(r"^(.*?)\s*\(([A-Z]{2})\)\s*$")


def _clean(fragment: str) -> str:
    return " ".join(html.unescape(_TAG_RE.sub(" ", fragment)).split())


def parse_page(page_slug: str, page_html: str, fetched_at: datetime) -> list[dict]:
    """The state links in a USAGov directory page's ``<main>``.

    A state link reads ``Texas (TX)`` and usually carries ``id="TX"``. Links without a state (menus, share buttons,
    in-page anchors) are left out: the index is of per-state directories.
    """
    m = _MAIN_RE.search(page_html)
    main = m.group(0) if m else page_html
    t = _TITLE_RE.search(main)
    title = _clean(t.group(1)) if t else None
    rows: dict[str, dict] = {}
    for attrs_s, inner in _A_RE.findall(main):
        attrs = dict(_ATTR_RE.findall(attrs_s))
        href = html.unescape(attrs.get("href", "")).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        if href.startswith("/"):
            href = BASE + href
        text = _clean(inner)
        sm = _STATE_TEXT_RE.match(text)
        code = (sm.group(2) if sm else None) or (
            attrs.get("id") if re.fullmatch(r"[A-Z]{2}", attrs.get("id", "")) else None
        )
        if not code:
            continue
        rows[href] = {
            "page_slug": page_slug,
            "page_url": f"{BASE}/{page_slug}",
            "page_title": title,
            "link_text": text,
            "link_url": href,
            "state_code": code,
            "state": sm.group(1) if sm else None,
            "fetched_at": fetched_at,
        }
    return list(rows.values())


def fetch_pages(pages: tuple[str, ...] | list[str]) -> list[dict]:
    out: list[dict] = []
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
    ) as client:
        for i, slug in enumerate(pages):
            if i:
                time.sleep(CRAWL_DELAY_S)
            url = f"{BASE}/{slug}"
            r = client.get(url)
            if r.status_code in (403, 429):
                logger.error(
                    "{} on {}: stopping (AGENTS.md scraping rules)", r.status_code, url
                )
                break
            if r.status_code != 200:
                logger.warning("{} on {}: skipped", r.status_code, url)
                continue
            rows = parse_page(slug, r.text, datetime.now(UTC))
            logger.info("{}: {} state links", slug, len(rows))
            out.extend(rows)
    return out


def upsert(conn, rows: list[dict]) -> int:
    from psycopg2.extras import execute_values

    if not rows:
        return 0
    cols = list(rows[0])
    keys = ("page_slug", "link_url")
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c not in keys)
    sql = (
        f"insert into {TABLE} ({', '.join(cols)}) values %s "
        f"on conflict ({', '.join(keys)}) do update set {updates}"
    )
    with conn.cursor() as cur:
        for stmt in DDL:
            cur.execute(stmt)
        execute_values(cur, sql, [tuple(r[c] for c in cols) for r in rows])
    conn.commit()
    return len(rows)


def run(pages: list[str], dry_run: bool = False) -> int:
    rows = fetch_pages(pages)
    states = {r["state_code"] for r in rows}
    logger.info(
        "{:,} links across {} pages, {} states", len(rows), len(pages), len(states)
    )
    if dry_run:
        logger.success("Dry run: nothing written")
        return len(rows)
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        n = upsert(conn, rows)
    finally:
        conn.close()
    logger.success("Upserted {:,} rows into {}", n, TABLE)
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--pages",
        nargs="+",
        default=list(PAGES),
        choices=PAGES,
        help="USAGov page slugs",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="Fetch and parse, write nothing"
    )
    args = ap.parse_args(argv)
    load_dotenv(_ROOT / ".env")
    run(args.pages, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
