"""Land NHTSA's FARS crash file (one row per deadly crash) in bronze (#4022).

    python -m ingestion.fars.load --years 2020-2024            # download each year's zip + load
    python -m ingestion.fars.load --years 2024 --no-download   # load the cached zip
    python -m ingestion.fars.load --years 2020-2024 --dry-run  # parse and check, write nothing
    python -m ingestion.fars.load --years 2024 --dsn URL       # write somewhere other than the local warehouse

Source: NHTSA's Fatality Analysis Reporting System, one national file a year of every crash on a public road in which
someone died (``https://static.nhtsa.gov/nhtsa/downloads/FARS/<year>/National/FARS<year>NationalCSV.zip``, about
33 MB zipped). It is public U.S. government data, fetched from a ``.gov`` host one file at a time, identified as
``open-navigator``.

Only the crash-level file, ``accident.csv``, is read. The person, vehicle and other files (age, sex, race, alcohol and
drug results, injuries) are never opened, so they can't reach bronze or the site (#4022, Privacy). Each crash lands as
raw JSONB, unique on ``(crash_year, st_case)``; dbt does all typing and decides what is served (the mart
``fatal_crash`` leaves out the exact day and hour). Nothing is deleted: a case a corrected file drops keeps its older
``loaded_at``, and staging keeps only each year's latest load. ``is_final`` is false for a year past ``--final-through``: NHTSA's
newest file is its Annual Report File, which can change when the final file comes out.

A year far shorter than its last load (under ``--min-ratio``) is refused as a likely truncated download, and the whole
run is rolled back; pass ``--force`` to load it anyway. Exit codes: 2 bad years or no cached file, 3 a file that isn't
the expected zip, 4 a likely truncated year, 5 a failed download (a 403 or 429 included).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

SOURCE_URL = "https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/FARS{year}NationalCSV.zip"
CACHE_DIR = Path("data/cache/fars")
TABLE = "bronze.bronze_fars_accident"
CRASH_FILE = "accident.csv"
FIRST_YEAR = 1975
# NHTSA's newest published year is its Annual Report File (2024 on 2026-12-15); years up to this one are final.
FINAL_THROUGH = 2023
REQUIRED_COLUMNS = ("ST_CASE", "STATE", "COUNTY", "MONTH", "FATALS", "LATITUDE", "LONGITUD")


class FeedError(ValueError):
    """The zip or its crash file isn't what this loader expects."""


def source_url(year: int) -> str:
    return SOURCE_URL.format(year=year)


def parse_years(text: str) -> list[int]:
    """``2024``, ``2020-2024`` or ``2020,2022`` → sorted years. Refuses years outside FARS (1975 on) or the future."""
    years: set[int] = set()
    this_year = datetime.now(UTC).year
    for part in (p.strip() for p in text.split(",") if p.strip()):
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo, hi = int(lo_s), int(hi_s)
            if lo > hi:
                raise ValueError(f"year range {part!r} runs backwards")
            years.update(range(lo, hi + 1))
        else:
            years.add(int(part))
    bad = [y for y in years if y < FIRST_YEAR or y >= this_year]
    if bad or not years:
        raise ValueError(f"years must be {FIRST_YEAR} to {this_year - 1}: {sorted(bad) or text!r}")
    return sorted(years)


def crash_csv_bytes(zip_bytes: bytes) -> bytes:
    """The crash file's bytes from a year's zip, wherever it sits and however it is cased (``ACCIDENT.CSV``). No other
    member is read."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as e:
        raise FeedError(f"not a zip file: {e}") from e
    with zf:
        names = [n for n in zf.namelist() if n.replace("\\", "/").rsplit("/", 1)[-1].lower() == CRASH_FILE]
        if len(names) != 1:
            raise FeedError(f"expected one {CRASH_FILE} in the zip, found {len(names)}")
        return zf.read(names[0])


def _decode(data: bytes) -> str:
    # Recent files are UTF-8; older ones are Windows-1252 (accented place names).
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def st_case(row: dict) -> str | None:
    """The crash's case number (``ST_CASE``, unique within a year)."""
    return (row.get("ST_CASE") or "").strip() or None


def parse_rows(data: bytes) -> list[dict]:
    reader = csv.DictReader(io.StringIO(_decode(data)))
    fields = [f.strip().upper() for f in (reader.fieldnames or [])]
    missing = [c for c in REQUIRED_COLUMNS if c not in fields]
    if missing:
        raise FeedError(
            f"columns missing: {missing}; NHTSA may have changed the file. Update ingestion.fars.load and its staging model."
        )
    reader.fieldnames = fields
    rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
    rows = [r for r in rows if st_case(r)]
    if not rows:
        raise FeedError("no crash rows")
    return rows


def bronze_rows(
    rows: list[dict], *, year: int, file_sha256: str, loaded_at: datetime, final_through: int = FINAL_THROUGH
) -> list[tuple]:
    """One tuple per crash: (crash_year, st_case, is_final, source_url, file_sha256, record, loaded_at). A repeated
    ``ST_CASE`` keeps its last row, so the upsert never sees a key twice."""
    out: dict[str, tuple] = {}
    for r in rows:
        key = st_case(r)
        out[key] = (
            year,
            key,
            year <= final_through,
            source_url(year),
            file_sha256,
            json.dumps(r, ensure_ascii=False),
            loaded_at,
        )
    return list(out.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        crash_year   integer     NOT NULL,
        st_case      text        NOT NULL,
        is_final     boolean     NOT NULL,
        source_url   text        NOT NULL,
        file_sha256  text        NOT NULL,
        record       jsonb       NOT NULL,
        loaded_at    timestamptz NOT NULL,
        PRIMARY KEY (crash_year, st_case)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (crash_year, st_case, is_final, source_url, file_sha256, record, loaded_at)
    VALUES %s
    ON CONFLICT (crash_year, st_case) DO UPDATE SET
        is_final = EXCLUDED.is_final, source_url = EXCLUDED.source_url, file_sha256 = EXCLUDED.file_sha256,
        record = EXCLUDED.record, loaded_at = EXCLUDED.loaded_at
"""

# The crashes the year's file listed last time, to catch a truncated download.
LISTED_SQL = f"SELECT count(*) FROM {TABLE} WHERE crash_year = %s"


def cache_path(cache_dir: Path, year: int) -> Path:
    return cache_dir / f"FARS{year}NationalCSV.zip"


def download(cache_dir: Path, year: int) -> Path:
    import httpx
    from core_lib.http import USER_AGENT

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_path(cache_dir, year)
    url = source_url(year)
    with httpx.Client(timeout=600.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        resp = client.get(url)
        if resp.status_code in (403, 429):
            raise FeedError(f"{url} answered {resp.status_code}; stopping (AGENTS.md Scraping)")
        resp.raise_for_status()
    # Write beside the target, then rename: a cut-off write never leaves a broken cached zip.
    part = target.with_suffix(".zip.part")
    part.write_bytes(resp.content)
    part.replace(target)
    logger.info("Downloaded {} ({:,} bytes)", url, len(resp.content))
    return target


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--years", required=True, help="A year, a range (2020-2024) or a list (2020,2022).")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR, help=f"Where the zips are kept (default {CACHE_DIR}).")
    parser.add_argument("--no-download", action="store_true", help="Load the cached zips instead of downloading.")
    parser.add_argument("--dry-run", action="store_true", help="Parse and check, but don't write.")
    parser.add_argument(
        "--final-through", type=int, default=FINAL_THROUGH, help=f"Last year whose file is final (default {FINAL_THROUGH})."
    )
    parser.add_argument("--min-ratio", type=float, default=0.9, help="Refuse a year shorter than this share of its last load.")
    parser.add_argument("--force", action="store_true", help="Load even a year far shorter than its last load.")
    parser.add_argument("--dsn", default="", help="Postgres URL for bronze (default: the local warehouse). Neon is never read.")
    args = parser.parse_args(argv)

    try:
        years = parse_years(args.years)
    except ValueError as e:
        logger.error(str(e))
        return 2

    loaded_at = datetime.now(UTC)
    by_year: dict[int, list[tuple]] = {}
    for year in years:
        try:
            path = cache_path(args.cache_dir, year) if args.no_download else download(args.cache_dir, year)
        except FeedError as e:
            logger.error("{}: {}", year, e)
            return 5
        except Exception as e:  # noqa: BLE001 - a failed download ends the run with a line, not a traceback
            logger.error("{}: download failed ({})", year, type(e).__name__)
            return 5
        if not path.exists():
            logger.error("{} not found (run without --no-download)", path)
            return 2
        data = path.read_bytes()
        try:
            parsed = parse_rows(crash_csv_bytes(data))
        except FeedError as e:
            logger.error("{}: {}", year, e)
            return 3
        sha = hashlib.sha256(data).hexdigest()
        by_year[year] = bronze_rows(
            parsed, year=year, file_sha256=sha, loaded_at=loaded_at, final_through=args.final_through
        )
        logger.info(
            "{}: {:,} crashes ({}; sha256 {})",
            year,
            len(by_year[year]),
            "final" if year <= args.final_through else "annual report file, not final",
            sha[:12],
        )
    if args.dry_run:
        logger.success("Dry run: {} year(s) parsed; nothing written", len(by_year))
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    from ingestion.shelters.directory import _dsn

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        for year, rows in by_year.items():
            cur.execute(LISTED_SQL, (year,))
            listed = cur.fetchone()[0]
            if not (args.force or listed == 0 or len(rows) >= listed * args.min_ratio):
                logger.error(
                    "{}: file has {:,} crashes but the last load listed {:,}; likely truncated. Use --force.",
                    year,
                    len(rows),
                    listed,
                )
                conn.rollback()
                logger.error("Nothing was written: every year in this run is rolled back together.")
                return 4
            execute_values(cur, UPSERT_SQL, rows, page_size=2000)
        conn.commit()
    logger.success("Loaded {:,} crashes for {} into {}", sum(len(r) for r in by_year.values()), years, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
