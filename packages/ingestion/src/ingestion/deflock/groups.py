"""Land DeFlock's list of local groups in bronze from a browser-saved copy of the page (#2235).

    python -m ingestion.deflock.groups                      # newest *.html in data/cache/deflock/
    python -m ingestion.deflock.groups --html PATH          # a specific saved page
    python -m ingestion.deflock.groups --dry-run            # parse and report, write nothing
    python -m ingestion.deflock.groups --dsn URL            # write somewhere other than the local warehouse

Source: https://deflock.org/groups. The page is rendered in the browser from ``cms.deflock.me``, whose robots.txt
disallows everything, so this loader NEVER fetches anything. The owner saves the rendered page from a browser into
``data/cache/deflock/`` and this module parses that file. deflock.org itself allows crawling with
``Content-Signal: search=yes, ai-train=no, use=reference``; we list and link, nothing is trained.

The page (FoggedLens/deflock ``Groups.vue``) has an ``<h2>`` per section ("US", "Elsewhere"), an ``<h3>`` per state
(full name, or "Country - Region" outside the US), then a list whose items hold ``.v-list-item-title`` (group
name), ``.v-list-item-subtitle`` (city or area, "N/A" when none) and an ``<a href>`` to the group's link.

Each file lands as one batch (``scrape_batch_id`` = the file's sha256), so loading the same file again updates that
batch's rows in place instead of adding duplicates. dbt reads the newest batch (``stg_deflock__group``). A file
with no parsable group is refused.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from loguru import logger

SOURCE_URL = "https://deflock.org/groups"
CACHE_DIR = Path("data/cache/deflock")
TABLE = "bronze.bronze_deflock_group"

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        group_key        text        NOT NULL,
        name             text        NOT NULL,
        state            text        NOT NULL,
        area             text,
        country          text        NOT NULL,
        link_url         text,
        link_kind        text,
        source_url       text        NOT NULL,
        saved_file       text        NOT NULL,
        scrape_batch_id  text        NOT NULL,
        fetched_at       timestamptz NOT NULL,
        PRIMARY KEY (scrape_batch_id, group_key)
    );
"""

INSERT_SQL = f"""
    INSERT INTO {TABLE} (group_key, name, state, area, country, link_url, link_kind,
                         source_url, saved_file, scrape_batch_id, fetched_at)
    VALUES %s
    ON CONFLICT (scrape_batch_id, group_key) DO UPDATE SET
        name = EXCLUDED.name, state = EXCLUDED.state, area = EXCLUDED.area, country = EXCLUDED.country,
        link_url = EXCLUDED.link_url, link_kind = EXCLUDED.link_kind, source_url = EXCLUDED.source_url,
        saved_file = EXCLUDED.saved_file, fetched_at = EXCLUDED.fetched_at
"""

# (host suffix, kind); first match wins.
_KINDS = (
    ("instagram.com", "instagram"),
    ("facebook.com", "facebook"),
    ("fb.com", "facebook"),
    ("fb.me", "facebook"),
    ("discord.gg", "discord"),
    ("discord.com", "discord"),
    ("linktr.ee", "linktree"),
    ("x.com", "x"),
    ("twitter.com", "x"),
    ("bsky.app", "bluesky"),
    ("reddit.com", "reddit"),
)


def link_kind(url: str | None) -> str | None:
    """Where a link points: a social network by host, else 'website'. None for no link."""
    if not url:
        return None
    host = (urlsplit(url).hostname or "").lower()
    for suffix, kind in _KINDS:
        if host == suffix or host.endswith("." + suffix):
            return kind
    return "website"


def _clean(value: str | None) -> str | None:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text or None


def _area(value: str | None) -> str | None:
    text = _clean(value)
    return None if text is None or text.lower() in {"n/a", "na", "none", "-"} else text


def group_key(name: str, state: str, link_url: str | None = None) -> str:
    """md5(lower(name)|state|link). The link is part of the key: DeFlock lists two "DeFlock CT" groups under
    Connecticut, each with its own link, and both must survive (#2235). Only exact repeats merge."""
    return hashlib.md5(
        f"{name.lower()}|{state}|{link_url or ''}".encode(), usedforsecurity=False
    ).hexdigest()


def _country(state_label: str, section: str | None) -> str:
    if section and section.strip().upper() == "US":
        return "US"
    return state_label.split(" - ", 1)[0].strip()


def _has_class(tag, fragment: str) -> bool:
    return any(fragment in c for c in (tag.get("class") or []))


def parse_groups(html: str) -> list[dict]:
    """Groups in document order: name, state (as shown), area, country, link_url, link_kind.

    Walks the ``h2``/``h3`` headings and every ``.v-list-item-title`` in document order: an ``h3`` sets the state
    (the group's region as shown), the nearest earlier ``h2`` is the section. A title before any ``h3`` has no
    state and is skipped, since state is part of the key.
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    section: str | None = None
    state: str | None = None
    groups: list[dict] = []
    seen: set[str] = set()
    skipped = 0

    def subtitle_of(tag):
        return tag.find(lambda t: _has_class(t, "v-list-item-subtitle"))

    for el in soup.find_all(
        lambda t: t.name in ("h2", "h3") or _has_class(t, "v-list-item-title")
    ):
        if el.name == "h2":
            section, state = _clean(el.get_text(" ")), None
            continue
        if el.name == "h3":
            state = _clean(el.get_text(" "))
            continue
        name = _clean(el.get_text(" "))
        if not name or not state:
            skipped += 1
            continue
        # The item: the widest ancestor that still holds only this title, so it never reads a neighbour's link.
        item = el
        while item.parent is not None and item.parent.name not in (
            "body",
            "[document]",
            "html",
        ):
            if (
                item.parent.find(["h2", "h3"])
                or len(
                    item.parent.find_all(lambda t: _has_class(t, "v-list-item-title"))
                )
                > 1
            ):
                break
            item = item.parent
        subtitle = subtitle_of(item) if item is not None else None
        anchor = item.find("a", href=True) if item is not None else None
        url = _clean(anchor["href"]) if anchor else None
        if url and not url.lower().startswith(("http://", "https://")):
            url = None  # only web links reach the site; never a javascript: or data: href
        key = group_key(name, state, url)
        if key in seen:
            continue
        seen.add(key)
        groups.append(
            {
                "group_key": key,
                "name": name,
                "state": state,
                "area": _area(subtitle.get_text(" ")) if subtitle else None,
                "country": _country(state, section),
                "link_url": url,
                "link_kind": link_kind(url),
            }
        )
    if skipped:
        # A title with no name or no state heading above it: a sign the page layout changed.
        logger.warning("skipped {} list items with no name or no state heading", skipped)
    return groups


def newest_saved_page(cache_dir: Path) -> Path | None:
    pages = sorted(
        cache_dir.glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return pages[0] if pages else None


def bronze_rows(
    groups: list[dict], *, saved_file: str, batch_id: str, fetched_at: datetime
) -> list[tuple]:
    return [
        (
            g["group_key"],
            g["name"],
            g["state"],
            g["area"],
            g["country"],
            g["link_url"],
            g["link_kind"],
            SOURCE_URL,
            saved_file,
            batch_id,
            fetched_at,
        )
        for g in groups
    ]


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read."""
    if explicit and explicit.strip():
        return explicit.strip()
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "DATABASE_URL"):
        url = (os.environ.get(var) or "").strip()
        if url.startswith(("postgresql://", "postgres://")):
            return url
    raise RuntimeError(
        "No local database URL configured: pass --dsn or set OPEN_NAVIGATOR_DATABASE_URL "
        "(or a Postgres DATABASE_URL). Neon variables are never read."
    )


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--html",
        type=Path,
        help=f"The saved page (default: newest *.html in {CACHE_DIR}).",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Parse and report, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    args = parser.parse_args(argv)

    path = args.html or newest_saved_page(CACHE_DIR)
    if path is None or not path.exists():
        logger.error(
            "No saved page found: save https://deflock.org/groups from a browser into {}",
            CACHE_DIR,
        )
        return 2
    data = path.read_bytes()
    parsed = parse_groups(data.decode("utf-8", errors="replace"))
    if not parsed:
        logger.error(
            "{}: no groups parsed; the page layout may have changed. Nothing landed.",
            path.name,
        )
        return 3
    logger.info(
        "{}: {:,} groups in {:,} states or regions",
        path.name,
        len(parsed),
        len({g["state"] for g in parsed}),
    )
    if args.dry_run:
        for g in parsed[:5]:
            logger.info(
                "{} | {} | {} | {}", g["state"], g["name"], g["area"], g["link_kind"]
            )
        logger.success("Dry run: {:,} groups parsed, nothing written", len(parsed))
        return 0

    rows = bronze_rows(
        parsed,
        saved_file=path.name,
        batch_id=hashlib.sha256(data).hexdigest(),
        fetched_at=datetime.now(UTC),
    )
    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        execute_values(cur, INSERT_SQL, rows)
        conn.commit()
    logger.success("Loaded {:,} DeFlock local groups into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
