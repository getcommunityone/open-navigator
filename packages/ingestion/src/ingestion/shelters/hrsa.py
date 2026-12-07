"""Land HRSA health center service sites in bronze (#2285).

    python -m ingestion.shelters.hrsa                  # download + load
    python -m ingestion.shelters.hrsa --no-download    # load the cached file
    python -m ingestion.shelters.hrsa --dry-run        # parse and check, write nothing
    python -m ingestion.shelters.hrsa --dsn URL        # write somewhere other than the local warehouse

Source: HRSA Data Warehouse (https://data.hrsa.gov/), "Health Center Service Delivery and
Look-Alike Sites": every active site of a federally qualified health center (FQHC) or FQHC
look-alike, the clinics HRSA's Find a Health Center tool shows. They serve anyone, on a sliding
fee. It is public U.S. government data. One download per run, identified as ``open-navigator``.

Each CSV row lands as raw JSONB keyed by ``site_key``, the site's "BPHC Assigned Number"
(one per site). The file has no personal data
(sites and organizations only). ``first_seen_at`` is kept; ``last_seen_at`` moves to this run.
dbt does all typing (``stg_hrsa__health_center_site``).

A file far shorter than the last load (under ``--min-ratio`` of it) is refused as a likely
truncated download; pass ``--force`` to load it anyway.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

FEED_URL = (
    "https://data.hrsa.gov/DataDownload/DD_Files/"
    "Health_Center_Service_Delivery_and_LookAlike_Sites.csv"
)
CACHE_DIR = Path("data/cache/shelters")
CACHE_FILE = "hrsa_health_center_sites.csv"
TABLE = "bronze.bronze_hrsa_health_center_site"
REQUIRED_COLUMNS = (
    "BPHC Assigned Number",
    "Site Name",
    "Site Address",
    "Site City",
    "Site State Abbreviation",
    "Site Postal Code",
    "Geocoding Artifact Address Primary X Coordinate",
    "Geocoding Artifact Address Primary Y Coordinate",
)


class FeedError(ValueError):
    """The file isn't the CSV this loader expects."""


def site_key(row: dict) -> str | None:
    """The site's BPHC assigned number (one per site, e.g. ``BPS-H80-021694``)."""
    return (row.get("BPHC Assigned Number") or "").strip() or None


def parse_rows(data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise FeedError(
            f"columns missing: {missing}; HRSA may have changed the file. "
            "Update ingestion.shelters.hrsa and stg_hrsa__health_center_site."
        )
    rows = [r for r in reader if site_key(r)]
    if not rows:
        raise FeedError("no site rows")
    return rows


def bronze_rows(
    rows: list[dict], *, file_sha256: str, seen_at: datetime
) -> list[tuple]:
    out: dict[str, tuple] = {}
    for r in rows:
        key = site_key(r)
        out[key] = (
            key,
            FEED_URL,
            file_sha256,
            json.dumps(r, ensure_ascii=False),
            seen_at,
            seen_at,
        )
    return list(out.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        site_key       text        PRIMARY KEY,
        source_url     text        NOT NULL,
        file_sha256    text        NOT NULL,
        record         jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (site_key, source_url, file_sha256, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (site_key) DO UPDATE SET
        source_url = EXCLUDED.source_url, file_sha256 = EXCLUDED.file_sha256,
        record = EXCLUDED.record, last_seen_at = EXCLUDED.last_seen_at
"""

LISTED_SQL = f"SELECT count(*) FROM {TABLE} WHERE last_seen_at = (SELECT max(last_seen_at) FROM {TABLE})"


def download(cache_dir: Path) -> Path:
    import httpx

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / CACHE_FILE
    with httpx.Client(
        timeout=300.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
    ) as client:
        from scrapers.net.direct import get_with_direct_fallback

        resp = get_with_direct_fallback(client, FEED_URL)
        resp.raise_for_status()
    target.write_bytes(resp.content)
    logger.info("Downloaded {} ({:,} bytes)", FEED_URL, len(resp.content))
    return target


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Where the file is kept (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Load the cached file instead of downloading.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Parse and check, but don't write."
    )
    parser.add_argument(
        "--min-ratio",
        type=float,
        default=0.5,
        help="Refuse a file shorter than this share of the last load.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Load even a file far shorter than the last load.",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    path = args.cache_dir / CACHE_FILE if args.no_download else download(args.cache_dir)
    if not path.exists():
        logger.error("{} not found (run without --no-download)", path)
        return 2
    data = path.read_bytes()
    try:
        parsed = parse_rows(data)
    except FeedError as e:
        logger.error(str(e))
        return 3
    sha = hashlib.sha256(data).hexdigest()
    rows = bronze_rows(parsed, file_sha256=sha, seen_at=datetime.now(UTC))
    logger.info(
        "{}: {:,} health center sites (sha256 {})", path.name, len(rows), sha[:12]
    )
    if args.dry_run:
        logger.success("Dry run: file parsed; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        cur.execute(LISTED_SQL)
        listed = cur.fetchone()[0]
        if not (args.force or listed == 0 or len(rows) >= listed * args.min_ratio):
            logger.error(
                "File has {:,} sites but the last load listed {:,}; likely truncated. Use --force.",
                len(rows),
                listed,
            )
            return 4
        execute_values(cur, UPSERT_SQL, rows, page_size=2000)
        conn.commit()
    logger.success("Loaded {:,} HRSA health center sites into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
