"""Land HomelessShelterDirectory.org listings in bronze (#2285).

    python -m ingestion.shelters.directory                    # sweep every listing id, resuming
    python -m ingestion.shelters.directory --restart          # sweep from id 1 again
    python -m ingestion.shelters.directory --start 2000 --end 2100 --dry-run
    python -m ingestion.shelters.directory --dsn URL          # write somewhere other than the local warehouse

Source: HomelessShelterDirectory.org (https://www.homelessshelterdirectory.org/), a national
directory of about 14,600 shelters, food pantries and other services, linked from the National
Coalition for the Homeless resource page. Its city pages load listings from the site's own JSON
endpoint, ``LISTINGS_URL?ids=1,2,…``. This loader asks that endpoint for ten listing ids at a time,
from id 1 up, slowly (``--delay`` seconds between requests), identified as ``open-navigator``. The
site has no robots.txt and no terms of use (checked 2026-12-07). A 403 or 429 stops the run.
Connection failures behind the VPN retry once on the home line (``scrapers.net.direct``, #2014).

Privacy: only the fields in ``ALLOWED_FIELDS`` reach bronze (``sanitize``). They include the
shelter's own contact (name, email, fax): staff acting in their role are public, and bronze
keeps the full record while the gold mart doesn't serve them (#2299). Never stored: the
submitter's user id, session and IP address (the directory's own users) and the ``contacts``
enrichment blob scraped from data-broker sites. User-written reviews are never fetched.

Each listing lands as raw JSONB keyed by ``listing_id``. ``first_seen_at`` is kept and
``last_seen_at`` moves to this run. dbt does all typing and tagging
(``stg_shelter_directory__listing``, ``homeless_resource``). Progress is saved after every
request in ``data/cache/shelters/directory_progress.json``, so an interrupted run resumes.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

SITE = "https://www.homelessshelterdirectory.org"
LISTINGS_URL = f"{SITE}/get_listings_data.php"
CACHE_DIR = Path("data/cache/shelters")
PROGRESS_FILE = "directory_progress.json"
TABLE = "bronze.bronze_shelter_directory_listing"
USER_AGENT = (
    "open-navigator (civic data; https://github.com/getcommunityone/open-navigator)"
)
CHUNK = 10
DEFAULT_END = 25_000
# Stop once this many ids in a row come back empty, past the highest id seen.
EMPTY_RUN_STOP = 1_500

# Organization facts, the site's own service flags and the shelter's own contact. Everything
# else the endpoint returns is left behind; PERSONAL_FIELDS are listed so a test can prove
# they never get through.
ALLOWED_FIELDS: tuple[str, ...] = (
    "listing_id",
    "title",
    "subtitle",
    "description",
    "address",
    "address_2",
    "city",
    "county",
    "state",
    "zip",
    "phone",
    "website",
    "latitude",
    "longitude",
    "date_added",
    "last_update",
    "slug",
    "approved",
    "status",
    "redirect",
    "type",
    "hours",
    "mission",
    "donate_link",
    "facebook_url",
    "instagram_url",
    "twitter_url",
    "mens",
    "womens",
    "family",
    "seniors",
    "transitional",
    "foodbank",
    "soupkitchen",
    "baglunch",
    "dayshelter",
    "teens",
    "childrens",
    "domestic",
    "medical",
    "housing",
    "alcohol",
    "drug",
    "veteran",
    "legalaid",
    "mentalhealth",
    "generalsupport",
    "emergency",
    # The shelter's own contact: staff acting in their role are public (AGENTS.md). Kept in
    # bronze only; the gold mart doesn't serve them (#2299).
    "contact",
    "email",
    "fax",
)
# Never stored: the directory's own users (user id, session, IP) and a third-party
# enrichment blob scraped from data-broker sites that mixes in personal emails.
PERSONAL_FIELDS: tuple[str, ...] = (
    "contacts",
    "user_id",
    "session",
    "ip_address",
)


class StopFetching(RuntimeError):
    """The site said stop (403/429) or sent something that isn't the listing JSON."""


class EmptyAnswer(ValueError):
    """HTTP 200 with an empty body: one record in the chunk broke the site's JSON encoder."""


def sanitize(record: dict) -> dict:
    """Only the allowlisted organization fields, as the site wrote them."""
    return {k: record[k] for k in ALLOWED_FIELDS if k in record}


def parse_chunk(text: str) -> list[dict]:
    """The listings in one endpoint answer; ``null`` (no such ids) is an empty list."""
    if not text.strip():
        raise EmptyAnswer("empty answer")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise StopFetching(
            f"endpoint answered with something other than JSON: {e}"
        ) from e
    if data is None:
        return []
    if not isinstance(data, list):
        raise StopFetching("endpoint answered with JSON that isn't a list of listings")
    out = []
    for item in data:
        if isinstance(item, dict) and str(item.get("listing_id") or "").isdigit():
            out.append(sanitize(item))
    return out


def id_chunks(start: int, end: int, size: int = CHUNK) -> list[list[int]]:
    """Listing ids start..end inclusive, in request-sized groups."""
    ids = list(range(max(1, start), end + 1))
    return [ids[i : i + size] for i in range(0, len(ids), size)]


def bronze_rows(listings: list[dict], *, seen_at: datetime) -> list[tuple]:
    rows: dict[int, tuple] = {}
    for rec in listings:
        lid = int(rec["listing_id"])
        slug = (rec.get("slug") or "").strip()
        url = f"{SITE}/shelter/{slug}" if slug else SITE
        rows[lid] = (lid, url, json.dumps(rec, ensure_ascii=False), seen_at, seen_at)
    return list(rows.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        listing_id     integer     PRIMARY KEY,
        source_url     text        NOT NULL,
        record         jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (listing_id, source_url, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (listing_id) DO UPDATE SET
        source_url = EXCLUDED.source_url, record = EXCLUDED.record,
        last_seen_at = EXCLUDED.last_seen_at
"""


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read (#441)."""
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


def _load_progress(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _save_progress(path: Path, progress: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(progress, indent=2))


def fetch_chunk(client, ids: list[int]) -> list[dict]:
    from scrapers.net.direct import get_with_direct_fallback

    resp = get_with_direct_fallback(
        client, LISTINGS_URL, params={"ids": ",".join(map(str, ids))}
    )
    if resp.status_code in (403, 429):
        raise StopFetching(
            f"HTTP {resp.status_code} from {LISTINGS_URL}; stopping (back off, don't retry harder)"
        )
    resp.raise_for_status()
    return parse_chunk(resp.text)


def fetch_with_one_retry(client, ids: list[int], *, pause: float) -> list[dict]:
    """One chunk; a network error is retried once after ``pause`` seconds. 403/429 is never retried."""
    import httpx

    try:
        return fetch_chunk(client, ids)
    except httpx.HTTPError as e:
        logger.warning(
            "ids {}..{}: {}; retrying once after {:.0f}s", ids[0], ids[-1], e, pause
        )
        time.sleep(pause)
        return fetch_chunk(client, ids)


def fetch_ids(client, ids: list[int], *, pause: float, delay: float) -> list[dict]:
    """A chunk; when the site sends an empty answer, each id alone, skipping any that stay empty."""
    try:
        return fetch_with_one_retry(client, ids, pause=pause)
    except EmptyAnswer:
        pass
    out: list[dict] = []
    for one in ids:
        time.sleep(delay)
        try:
            out.extend(fetch_with_one_retry(client, [one], pause=pause))
        except EmptyAnswer:
            logger.warning(
                "listing id {}: the site sends an empty answer; skipped", one
            )
    return out


def finish_progress(progress: dict, *, reached_end: bool, seen_at: datetime) -> dict:
    """Progress after a run: back to id 1 only when the sweep reached the end of the directory."""
    out = dict(progress)
    if reached_end:
        out.update(next_id=1, last_complete_run=seen_at.isoformat())
    return out


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--start",
        type=int,
        default=0,
        help="First listing id (default: resume, else 1).",
    )
    parser.add_argument(
        "--end",
        type=int,
        default=DEFAULT_END,
        help=f"Last listing id to ask for (default {DEFAULT_END}).",
    )
    parser.add_argument(
        "--delay", type=float, default=2.0, help="Seconds between requests (default 2)."
    )
    parser.add_argument(
        "--restart",
        action="store_true",
        help="Ignore saved progress and start at id 1.",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Progress file folder (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and parse, write nothing to the database.",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    progress_path = args.cache_dir / PROGRESS_FILE
    progress = {} if args.restart else _load_progress(progress_path)
    start = args.start or (int(progress.get("next_id") or 1))
    max_seen = int(progress.get("max_seen_id") or 0)
    seen_at = datetime.now(UTC)
    logger.info(
        "Sweeping {} listing ids {}..{} ({}s apart)", SITE, start, args.end, args.delay
    )

    import httpx

    conn = cur = None
    if not args.dry_run:
        import psycopg2
        from psycopg2.extras import execute_values

        conn = psycopg2.connect(_dsn(args.dsn))
        cur = conn.cursor()
        cur.execute(CREATE_SQL)
        conn.commit()

    total = 0
    empty_run = 0
    reached_end = False
    try:
        with httpx.Client(
            timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            for ids in id_chunks(start, args.end):
                try:
                    listings = fetch_ids(
                        client, ids, pause=max(30.0, args.delay * 10), delay=args.delay
                    )
                except (StopFetching, httpx.HTTPError) as e:
                    logger.error(
                        "ids {}..{}: {}; stopping (progress saved)", ids[0], ids[-1], e
                    )
                    return 4
                if listings:
                    total += len(listings)
                    max_seen = max(
                        max_seen, max(int(x["listing_id"]) for x in listings)
                    )
                    empty_run = 0
                    if cur is not None:
                        execute_values(
                            cur, UPSERT_SQL, bronze_rows(listings, seen_at=seen_at)
                        )
                        conn.commit()
                else:
                    empty_run += len(ids)
                progress.update(
                    next_id=ids[-1] + 1,
                    max_seen_id=max_seen,
                    updated_at=datetime.now(UTC).isoformat(),
                )
                if not args.dry_run:
                    _save_progress(progress_path, progress)
                if ids[0] % 1000 < CHUNK:
                    logger.info(
                        "id {:,}: {:,} listings so far this run (highest id {:,})",
                        ids[0],
                        total,
                        max_seen,
                    )
                if max_seen and ids[-1] > max_seen and empty_run >= EMPTY_RUN_STOP:
                    logger.info(
                        "{:,} empty ids in a row past id {:,}; the directory ends there",
                        empty_run,
                        max_seen,
                    )
                    reached_end = True
                    break
                time.sleep(args.delay)
            else:
                reached_end = args.end >= DEFAULT_END
    finally:
        if conn is not None:
            conn.close()

    if not args.dry_run:
        _save_progress(
            progress_path,
            finish_progress(progress, reached_end=reached_end, seen_at=seen_at),
        )
    verb = (
        "Fetched (dry run, nothing written)" if args.dry_run else f"Loaded into {TABLE}"
    )
    logger.success("{} {:,} HomelessShelterDirectory listings", verb, total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
