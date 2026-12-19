"""Read each DeFlock local group's own website for a short description and dated events (#2237).

    python -m ingestion.deflock.group_sites --dry-run        # report which sites would be read, fetch nothing
    python -m ingestion.deflock.group_sites --limit 25       # read at most 25 sites
    python -m ingestion.deflock.group_sites --refresh        # re-read sites already read
    python -m ingestion.deflock.group_sites --dsn URL        # a warehouse other than the local one

Only groups whose listed link is a plain website (``link_kind = 'website'``) are visited. Instagram, Facebook,
Discord, Linktree, X, Bluesky and Reddit links are never read: they need a login or their terms forbid automated
collection (AGENTS.md). The reader is ``ingestion.org_events.fetch.PoliteClient``: it names ``open-navigator``,
honours robots.txt and Crawl-delay, waits at least 2 s between requests to one host, and stops for a host on a
403/429 or a bot check.

Per site it keeps the page's own description (meta description, else the first paragraph, at most 300 characters)
and any schema.org ``Event`` with a real date (title, start date, URL). Emails and phone numbers are stripped from
everything stored, and no organizer's name is taken from anywhere. Rows land in ``bronze.bronze_deflock_group_site``
with ``source_url`` and ``fetched_at``; ``group_key`` points at ``bronze.bronze_deflock_group`` (not a database
foreign key: that table's key is per batch). dbt's ``stg_deflock__group_site`` and the mart ``alpr_local_group``
read it.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from loguru import logger

from ingestion.deflock.groups import _dsn
from ingestion.org_events.fetch import Blocked, Disallowed, PoliteClient
from ingestion.org_events.parse import events_from_jsonld

TABLE = "bronze.bronze_deflock_group_site"
GROUP_TABLE = "bronze.bronze_deflock_group"
MAX_DESCRIPTION = 300
MAX_EVENTS = 20

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        group_key    text        NOT NULL,
        url          text        NOT NULL,
        description  text,
        events       jsonb       NOT NULL DEFAULT '[]'::jsonb,
        http_status  integer,
        source_url   text        NOT NULL,
        fetched_at   timestamptz NOT NULL,
        PRIMARY KEY (group_key, url)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (group_key, url, description, events, http_status, source_url, fetched_at)
    VALUES (%(group_key)s, %(url)s, %(description)s, %(events)s::jsonb, %(http_status)s, %(source_url)s, %(fetched_at)s)
    ON CONFLICT (group_key, url) DO UPDATE SET
        description = EXCLUDED.description, events = EXCLUDED.events, http_status = EXCLUDED.http_status,
        source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at
"""

# Newest batch of the groups list; website links only; skip a group read within the last N days unless --refresh.
SELECT_SQL = f"""
    SELECT DISTINCT g.group_key, g.link_url
    FROM {GROUP_TABLE} g
    WHERE g.scrape_batch_id = (SELECT scrape_batch_id FROM {GROUP_TABLE} ORDER BY fetched_at DESC, scrape_batch_id LIMIT 1)
      AND g.link_kind = 'website'
      AND g.link_url IS NOT NULL
      AND (%(refresh)s OR NOT EXISTS (
            SELECT 1 FROM {TABLE} s
            WHERE s.group_key = g.group_key AND s.url = g.link_url
              AND s.fetched_at > now() - make_interval(days => %(days)s)))
    ORDER BY g.group_key
"""

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(
    r"(?<!\w)(?:\+?\d{1,2}[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
)
_WS = re.compile(r"\s+")


def scrub(text: str | None) -> str | None:
    """Text with emails and phone numbers removed and whitespace tidied; None when nothing is left."""
    if not text:
        return None
    out = _PHONE.sub(" ", _EMAIL.sub(" ", text))
    out = _WS.sub(" ", out).strip(" \t-|,;:")
    return out or None


def _cut(text: str, limit: int = MAX_DESCRIPTION) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return (cut or text[: limit - 1]) + "…"


def describe(html: str) -> str | None:
    """The page's own words about itself: meta (or og:) description, else the first paragraph of 40+ characters."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html or "", "html.parser")
    for attrs in ({"name": "description"}, {"property": "og:description"}):
        tag = soup.find("meta", attrs=attrs)
        text = scrub(tag.get("content") if tag else None)
        if text:
            return _cut(text)
    for p in soup.find_all("p"):
        text = scrub(p.get_text(" "))
        if text and len(text) >= 40:
            return _cut(text)
    return None


def site_events(html: str, page_url: str) -> list[dict]:
    """schema.org Events with a real start date: title, start_date (ISO day) and url, soonest first."""
    found = events_from_jsonld(html, ein="", page_url=page_url)
    out: dict[tuple[str, str], dict] = {}
    for ev in found:
        title = scrub(ev.title)
        if not title:
            continue
        out.setdefault(
            (title.lower(), ev.start_date.isoformat()),
            {
                "title": title[:200],
                "start_date": ev.start_date.isoformat(),
                "url": ev.event_url or page_url,
            },
        )
    return sorted(out.values(), key=lambda e: (e["start_date"], e["title"]))[
        :MAX_EVENTS
    ]


def read_site(
    client: PoliteClient, group_key: str, url: str, *, fetched_at: datetime
) -> dict | None:
    """One bronze row for a group's website, or None when it must not be recorded as read (blocked, unreachable)."""
    row = {
        "group_key": group_key,
        "url": url,
        "description": None,
        "events": "[]",
        "http_status": None,
        "source_url": url,
        "fetched_at": fetched_at,
    }
    try:
        final_url, body = client.get_text(url)
    except Disallowed:
        logger.info("robots.txt disallows {}; skipped", urlsplit(url).hostname)
        return None
    except Blocked as err:
        logger.warning("{}: stopped for this host", err)
        return None
    except Exception as err:  # noqa: BLE001 - an unreachable site is skipped, not fatal
        logger.info("{} unreadable ({})", urlsplit(url).hostname, type(err).__name__)
        return None
    row["http_status"] = 200
    row["description"] = describe(body)
    row["events"] = json.dumps(site_events(body, final_url))
    return row


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--limit", type=int, default=0, help="Read at most this many sites (0 = all)."
    )
    parser.add_argument(
        "--refresh", action="store_true", help="Re-read sites already read."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="A site read within this many days is skipped.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List the sites that would be read; fetch nothing.",
    )
    parser.add_argument(
        "--dsn", default="", help="Postgres URL (default: the local warehouse)."
    )
    args = parser.parse_args(argv)

    import psycopg2

    with psycopg2.connect(_dsn(args.dsn)) as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute(SELECT_SQL, {"refresh": args.refresh, "days": args.days})
            todo = cur.fetchall()
        conn.commit()
        if args.limit:
            todo = todo[: args.limit]
        logger.info("{:,} group websites to read", len(todo))
        if args.dry_run:
            logger.success("Dry run: nothing fetched")
            return 0
        client = PoliteClient(min_interval=2.0)
        stored = 0
        try:
            for group_key, url in todo:
                row = read_site(client, group_key, url, fetched_at=datetime.now(UTC))
                if row is None:
                    continue
                with conn.cursor() as cur:
                    cur.execute(UPSERT_SQL, row)
                conn.commit()
                stored += 1
        finally:
            client.close()
    logger.success("Read {:,} of {:,} group websites into {}", stored, len(todo), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
