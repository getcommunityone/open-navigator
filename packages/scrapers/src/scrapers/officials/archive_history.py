"""Who sat on a council before we started looking, from archive.org's dated copies of its page (#6065).

    python -m scrapers.officials.archive_history --jurisdiction-id tuscaloosa_0177256 --show      # reads, saves nothing
    python -m scrapers.officials.archive_history --max-minutes 20 --apply                         # the places still to do

For each place whose council page the rules can read (``bronze_official_page_read``, outcome ``members``): one question to
archive.org for its copies since :data:`SINCE_YEAR`, at most one a month, then each copy, read by the same rules as
today's page. The members go to ``bronze.bronze_official_roster_sighting`` under the copy's own date. Each page asked
about is one row in ``bronze.bronze_official_archive_read``, so a stopped run carries on and no page is asked twice.

archive.org gets one request at a time, at least :data:`INTERVAL_S` seconds apart, from a client that names
``open-navigator`` and reads robots.txt. A 403 or 429 stops the whole run. When archive.org refuses one copy with 403, that
page is written down with what its other copies gave, so the next run starts behind it (#6093). No model is called.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import quote

from loguru import logger

from scrapers.officials.history import (
    ARCHIVE,
    CREATE_SIGHTING_SQL,
    insert_sightings,
    sightings,
)
from scrapers.platforms.http import Blocked, PlatformFetchError, PoliteClient

ARCHIVE_READ_TABLE = "bronze.bronze_official_archive_read"
SINCE_YEAR = 2024
INTERVAL_S = 2.0
MAX_ERRORS_IN_A_ROW = 5
#: How ``Blocked`` ends for a plain 403. A 429, a bot check or "stopped earlier in this run" is about us, not the page.
REFUSED_COPY = re.compile(r": http_403$")
CREATE_ARCHIVE_READ_SQL = f"""
CREATE TABLE IF NOT EXISTS {ARCHIVE_READ_TABLE} (
    jurisdiction_id text NOT NULL,
    source_url      text NOT NULL,
    copies_listed   integer NOT NULL,
    copies_read     integer NOT NULL,
    fetched_at      timestamptz NOT NULL,
    CONSTRAINT bronze_official_archive_read_pkey PRIMARY KEY (jurisdiction_id, source_url)
)
"""


@dataclass
class Page:
    jurisdiction_id: str
    url: str


@dataclass
class PageHistory:
    page: Page
    copies_listed: int = 0
    copies_read: int = 0  # copies that gave a whole council
    rows: list[dict[str, Any]] = field(default_factory=list)
    refused: str | None = None  # why archive.org refused one of its copies


def copies_url(page_url: str) -> str:
    return (
        f"https://web.archive.org/cdx/search/cdx?url={quote(page_url, safe='')}&output=json&fl=timestamp,digest"
        f"&filter=statuscode:200&collapse=timestamp:6&from={SINCE_YEAR}"
    )


def copy_url(stamp: str, page_url: str) -> str:
    """The copy as the site sent it, without archive.org's own toolbar (``id_``)."""
    return f"https://web.archive.org/web/{stamp}id_/{page_url}"


def listed_copies(body: str) -> list[tuple[str, str]]:
    """(timestamp, digest) of each copy, oldest first. An empty answer means archive.org keeps none."""
    rows = json.loads(body) if body.strip() else []
    return [(r[0], r[1]) for r in rows[1:] if len(r) == 2 and r[0].isdigit() and len(r[0]) == 14]


def copy_date(stamp: str) -> date:
    return datetime.strptime(stamp[:8], "%Y%m%d").date()


async def read_history(page: Page, client: PoliteClient, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> PageHistory:
    """Every dated copy of one council page, up to one that is refused.

    A 403 for one copy, after archive.org answered with the list, is about that copy: the page comes back with ``refused``
    set. Any other refusal is about us: ``Blocked`` is raised, and the page stays on the list.
    """
    from scrapers.officials.read_pages import page_people

    out = PageHistory(page)
    copies = listed_copies((await client.get(copies_url(page.url))).text)
    out.copies_listed = len(copies)
    seen: dict[str, list[dict[str, Any]]] = {}  # an unchanged page is read once
    for stamp, digest in copies:
        if digest not in seen:
            try:
                resp = await client.get(copy_url(stamp, page.url))
            except Blocked as exc:
                if not REFUSED_COPY.search(str(exc)):
                    raise
                out.refused = str(exc)
                return out
            except PlatformFetchError as exc:
                logger.debug("{} {}: {}", page.jurisdiction_id, stamp, exc)
                continue
            seen[digest] = page_people(resp.text.replace("\x00", ""), page.url, page.jurisdiction_id, now())
        rows = sightings(seen[digest], ARCHIVE, seen_on=copy_date(stamp), source_url=copy_url(stamp, page.url).replace("id_/", "/"))
        out.copies_read += bool(rows)
        out.rows += rows
    return out


# --- The warehouse ---------------------------------------------------------------------------------------------------
# The places with recorded meetings first: theirs are the meetings to label.
SELECT_SQL = f"""
WITH council_page AS (  -- under the address the link forwards to, when it does
    SELECT DISTINCT jurisdiction_id, CASE WHEN detail LIKE 'http%%' THEN detail ELSE source_url END AS source_url
    FROM bronze.bronze_official_page_read
    WHERE outcome = 'members' AND members_found >= 3
)
SELECT r.jurisdiction_id, r.source_url
FROM council_page r
LEFT JOIN public.jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id
WHERE (%(ids)s::text[] IS NULL OR r.jurisdiction_id = ANY(%(ids)s))
  AND (%(ids)s::text[] IS NOT NULL OR NOT EXISTS (
        SELECT 1 FROM {ARCHIVE_READ_TABLE} a WHERE a.jurisdiction_id = r.jurisdiction_id AND a.source_url = r.source_url))
ORDER BY EXISTS (SELECT 1 FROM public.recorded_meeting_year y
                 WHERE y.jurisdiction_id = r.jurisdiction_id AND y.meeting_year::int >= {SINCE_YEAR}) DESC,
         j.population DESC NULLS LAST, r.jurisdiction_id
LIMIT %(limit)s
"""


def ensure_tables(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute(CREATE_SIGHTING_SQL)
        cur.execute(CREATE_ARCHIVE_READ_SQL)
    conn.commit()


def save(conn: Any, history: PageHistory) -> None:
    with conn.cursor() as cur:
        insert_sightings(cur, history.rows)
        cur.execute(
            f"INSERT INTO {ARCHIVE_READ_TABLE} VALUES (%s, %s, %s, %s, now()) ON CONFLICT (jurisdiction_id, source_url) "
            "DO UPDATE SET copies_listed = EXCLUDED.copies_listed, copies_read = EXCLUDED.copies_read, fetched_at = EXCLUDED.fetched_at",
            (history.page.jurisdiction_id, history.page.url, history.copies_listed, history.copies_read),
        )
    conn.commit()


async def run(pages: Sequence[Page], *, on_history: Callable[[PageHistory], None], max_minutes: float = 0,
              client: PoliteClient | None = None) -> dict[str, Any]:
    """Read the pages one after another. Says how many were done, and whether archive.org refused us."""
    started, done, errors, refused = time.monotonic(), 0, 0, False
    async with client or PoliteClient(min_interval_s=INTERVAL_S, timeout_s=60.0) as polite:
        for page in pages:
            if max_minutes and time.monotonic() - started > max_minutes * 60:
                break
            try:
                history = await read_history(page, polite)
            except Blocked as exc:
                logger.error("archive.org refused us, so the run stops: {}", exc)
                refused = True
                break
            except (PlatformFetchError, ValueError) as exc:  # no answer about this page: it stays on the list
                logger.warning("{}: {}", page.jurisdiction_id, str(exc)[:200])
                errors += 1
                if errors >= MAX_ERRORS_IN_A_ROW:
                    break
                continue
            errors = 0
            on_history(history)
            done += 1
            if history.refused:
                logger.error("archive.org refused one copy, so the run stops and the next one starts at the next page: {}", history.refused)
                refused = True
                break
            if done % 20 == 0:
                rate = done / (time.monotonic() - started) * 3600
                logger.info("{}/{} pages, {:,.0f} an hour, {:.1f} h left", done, len(pages), rate, (len(pages) - done) / rate)
    return {"pages": len(pages), "done": done, "left": len(pages) - done, "refused": refused}


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2
    from dotenv import load_dotenv

    from scrapers.venues.bronze import local_dsn

    ap = argparse.ArgumentParser(prog="python -m scrapers.officials.archive_history", description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--jurisdiction-id", action="append", help="read this place, even if read before (repeatable)")
    ap.add_argument("--limit", type=int, help="at most this many pages")
    ap.add_argument("--max-minutes", type=float, default=0, help="start no new page after N minutes (default: no limit)")
    ap.add_argument("--apply", action="store_true", help="save to bronze (default: read and count only)")
    ap.add_argument("--show", action="store_true", help="print each copy's members")
    ap.add_argument("--dsn", help="local Postgres URL (default OPEN_NAVIGATOR_DATABASE_URL)")
    args = ap.parse_args(argv)
    load_dotenv()
    conn = psycopg2.connect(local_dsn(args.dsn))
    try:
        ensure_tables(conn)
        with conn.cursor() as cur:
            cur.execute(SELECT_SQL, {"ids": args.jurisdiction_id, "limit": args.limit})
            pages = [Page(*r) for r in cur.fetchall()]
        conn.commit()
        logger.info("{} council pages to look up on archive.org{}", len(pages), "" if args.apply else " (dry run)")
        total = [0, 0]

        def on_history(h: PageHistory) -> None:
            total[0] += h.copies_read
            total[1] += len(h.rows)
            if args.show:
                for day in sorted({r["seen_on"] for r in h.rows}):
                    print(h.page.jurisdiction_id, day, "; ".join(f"{r['full_name']} ({r['title']})" for r in h.rows if r["seen_on"] == day), flush=True)
            if args.apply:
                save(conn, h)

        result = asyncio.run(run(pages, on_history=on_history, max_minutes=args.max_minutes))
        logger.success("{}; {} copies with a whole council, {} member rows", result, *total)
        return 1 if result["refused"] else 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
