"""Land NHTSA's record of deadly road crashes (FARS) in bronze (#4022).

    python -m ingestion.fars.load                        # the five published years, 2020 to 2024
    python -m ingestion.fars.load --years 2023-2024      # only these years
    python -m ingestion.fars.load --no-download          # load the cached files
    python -m ingestion.fars.load --dry-run              # read and check, write nothing
    python -m ingestion.fars.load --dsn URL              # write somewhere other than the local warehouse

Source: the Fatality Analysis Reporting System, National Highway Traffic Safety Administration
(https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars). One zip a year holds every crash on a
public road in the 50 states and DC in which someone died within 30 days. Public U.S. government data.

**Only ``accident.csv`` is read**, the crash-level file: where, when, how many people died. The person, vehicle and
toxicology files in the same zip (age, sex, race, alcohol and drug results, injuries) are never opened or stored.

Each row lands whole as JSONB keyed by (crash_year, st_case); dbt does the typing (``stg_fars__accident``). Nothing is
ever removed: ``first_seen_at`` is kept and ``last_seen_at`` moves to this run. NHTSA reissues a year's file when it is
made final and can leave a case out of it, so staging reads only each year's newest load.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from core_lib.http import USER_AGENT
from loguru import logger

from ingestion.shelters.directory import _dsn

URL_TEMPLATE = (
    "https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/"
    "FARS{year}NationalCSV.zip"
)
CACHE_DIR = Path("data/cache/fars")
TABLE = "bronze.bronze_fars_accident"
DEFAULT_YEARS = "2020-2024"
FIRST_YEAR = 1975
#: Seconds between two files.
PAUSE_S = 3.0
REQUIRED_COLUMNS = (
    "STATE",
    "ST_CASE",
    "COUNTY",
    "CITYNAME",
    "YEAR",
    "MONTH",
    "PEDS",
    "FATALS",
    "TWAY_ID",
    "LATITUDE",
    "LONGITUD",
)


class FeedError(ValueError):
    """The file isn't the one this loader expects."""


def parse_years(text: str) -> list[int]:
    """``2023`` / ``2020-2024`` / ``2020,2022`` -> sorted years."""
    years: set[int] = set()
    for part in text.split(","):
        m = re.fullmatch(r"\s*(\d{4})(?:\s*-\s*(\d{4}))?\s*", part)
        if not m:
            raise ValueError(f"not a year or a range of years: {part!r}")
        first, last = int(m[1]), int(m[2] or m[1])
        if first < FIRST_YEAR or last < first:
            raise ValueError(f"not a valid range: {part.strip()!r}")
        years.update(range(first, last + 1))
    return sorted(years)


def read_accidents(data: bytes, year: int) -> list[dict[str, str]]:
    """The crash rows of one year's zip. No other file in the zip is opened."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise FeedError(f"{year}: not a zip file") from e
    names = [n for n in archive.namelist() if Path(n.lower()).name == "accident.csv"]
    if len(names) != 1:
        raise FeedError(f"{year}: expected one accident.csv, found {names}")
    raw = archive.read(names[0])
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # some years are Windows-encoded
        text = raw.decode("cp1252", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise FeedError(
            f"{year}: columns missing: {missing}; NHTSA may have changed the file. "
            "Update ingestion.fars.load and stg_fars__accident."
        )
    rows = list(reader)
    if not rows:
        raise FeedError(f"{year}: no crash rows")
    other = {r["YEAR"] for r in rows} - {str(year)}
    if other:
        raise FeedError(f"{year}: the file holds other years: {sorted(other)[:5]}")
    cases = [r["ST_CASE"] for r in rows]
    if len(set(cases)) != len(cases) or not all(c.strip().isdigit() for c in cases):
        raise FeedError(f"{year}: ST_CASE is not one number per crash")
    return rows


def bronze_rows(
    rows: list[dict[str, str]], *, year: int, file_sha256: str, seen_at: datetime
) -> list[tuple]:
    url = URL_TEMPLATE.format(year=year)
    return [
        (
            year,
            int(r["ST_CASE"]),
            url,
            file_sha256,
            json.dumps(r, ensure_ascii=False),
            seen_at,
            seen_at,
        )
        for r in rows
    ]


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        crash_year     integer     NOT NULL,
        st_case        integer     NOT NULL,
        source_url     text        NOT NULL,
        file_sha256    text        NOT NULL,
        record         jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL,
        PRIMARY KEY (crash_year, st_case)
    );
"""
UPSERT_SQL = f"""
    INSERT INTO {TABLE} (crash_year, st_case, source_url, file_sha256, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (crash_year, st_case) DO UPDATE SET
        source_url = EXCLUDED.source_url, file_sha256 = EXCLUDED.file_sha256,
        record = EXCLUDED.record, last_seen_at = EXCLUDED.last_seen_at
"""
LISTED_SQL = f"""
    SELECT count(*) FROM {TABLE}
    WHERE crash_year = %s AND last_seen_at = (SELECT max(last_seen_at) FROM {TABLE} WHERE crash_year = %s)
"""


def cache_path(cache_dir: Path, year: int) -> Path:
    return cache_dir / f"FARS{year}NationalCSV.zip"


def download(cache_dir: Path, year: int) -> Path:
    import httpx
    from scrapers.net.direct import get_with_direct_fallback

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(cache_dir, year)
    url = URL_TEMPLATE.format(year=year)
    with httpx.Client(
        timeout=300.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
    ) as client:
        resp = get_with_direct_fallback(client, url)
        resp.raise_for_status()
    target.write_bytes(resp.content)
    logger.info("Downloaded {} ({:,} bytes)", url, len(resp.content))
    return target


def load_year(conn, year: int, rows: list[tuple], min_ratio: float) -> bool:
    """Upsert one year in one transaction. False when the file is far shorter than that year's last load."""
    from psycopg2.extras import execute_values

    with conn, conn.cursor() as cur:
        cur.execute(LISTED_SQL, (year, year))
        listed = cur.fetchone()[0]
        if listed and len(rows) < listed * min_ratio:
            logger.error(
                "{}: the file has {:,} crashes but the last load listed {:,}; likely cut short. Nothing changed.",
                year,
                len(rows),
                listed,
            )
            return False
        execute_values(cur, UPSERT_SQL, rows, page_size=2000)
    return True


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--years", default=DEFAULT_YEARS, help="Default 2020-2024.")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    parser.add_argument("--no-download", action="store_true", help="Use cached files.")
    parser.add_argument("--dry-run", action="store_true", help="Check, don't write.")
    parser.add_argument(
        "--min-ratio",
        type=float,
        default=0.9,
        help="Refuse a year's file shorter than this share of that year's last load.",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)
    try:
        years = parse_years(args.years)
    except ValueError as e:
        parser.error(str(e))

    # Every file is read and checked before anything is written.
    ready: dict[int, list[tuple]] = {}
    for i, year in enumerate(years):
        path = cache_path(args.cache_dir, year)
        if not args.no_download:
            if i:
                time.sleep(PAUSE_S)
            path = download(args.cache_dir, year)
        if not path.exists():
            logger.error("{} not found (run without --no-download)", path)
            return 2
        data = path.read_bytes()
        try:
            rows = read_accidents(data, year)
        except FeedError as e:
            logger.error(str(e))
            return 3
        ready[year] = bronze_rows(
            rows,
            year=year,
            file_sha256=hashlib.sha256(data).hexdigest(),
            seen_at=datetime.now(UTC),
        )
        logger.info("{}: {:,} deadly crashes", year, len(rows))
    if args.dry_run:
        logger.success("Dry run: files read; nothing written")
        return 0

    import psycopg2

    conn = psycopg2.connect(_dsn(args.dsn))
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
        for year, rows in ready.items():
            if not load_year(conn, year, rows, args.min_ratio):
                return 4
            logger.success("{}: loaded {:,} crashes into {}", year, len(rows), TABLE)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
