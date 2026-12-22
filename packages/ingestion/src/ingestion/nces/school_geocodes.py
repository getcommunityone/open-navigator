"""Load the NCES EDGE public school geocodes (a point for every public school) into bronze (#4222).

    python -m ingestion.nces.school_geocodes --dry-run
    python -m ingestion.nces.school_geocodes
    python -m ingestion.nces.school_geocodes --file data/cache/nces/edge_geocode_publicsch_2425/EDGE_GEOCODE_PUBLICSCH_2425.zip

Source: National Center for Education Statistics, Education Demographic and Geographic Estimates (EDGE), "Public
School Geocodes, 2024-25" (https://nces.ed.gov/programs/edge/Geographic/SchoolLocations). One row per school in the
Common Core of Data directory, keyed by NCESSCH, with the school's latitude and longitude, its county and locale code.
Public domain (U.S. Department of Education). No student data: the file holds locations only.

The zip is fetched once, identified as ``open-navigator``, and kept under ``data/cache/nces/edge_geocode_publicsch_2425/``.
An existing file is read, not fetched again. Its pipe-delimited ``.TXT`` has no header row; the columns are the ones the
``.xlsx`` in the same zip names (``COLUMNS``). Bronze keeps every value as text, as published; typing is done in dbt.
"""

from __future__ import annotations

import argparse
import csv
import io
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine

SCHOOL_YEAR = "2024-2025"
SOURCE_URL = "https://nces.ed.gov/programs/edge/data/EDGE_GEOCODE_PUBLICSCH_2425.zip"
CACHE_DIR = Path("data/cache/nces/edge_geocode_publicsch_2425")
ZIP_NAME = "EDGE_GEOCODE_PUBLICSCH_2425.zip"
TXT_NAME = "EDGE_GEOCODE_PUBLICSCH_2425.TXT"
TABLE = "bronze.bronze_nces_school_geocode"

#: The .TXT's columns, in order, as the .xlsx header names them (2024-25 release).
COLUMNS = [
    "NCESSCH",
    "LEAID",
    "NAME",
    "OPSTFIPS",
    "STREET",
    "CITY",
    "STATE",
    "ZIP",
    "STFIP",
    "CNTY",
    "NMCNTY",
    "LOCALE",
    "LAT",
    "LON",
    "CBSA",
    "NMCBSA",
    "CBSATYPE",
    "CSA",
    "NMCSA",
    "CD",
    "SLDL",
    "SLDU",
    "SCHOOLYEAR",
]
COLS = [c.lower() for c in COLUMNS]
ALL_COLS = [*COLS, "source_url", "fetched_at"]
PK = ["schoolyear", "ncessch"]

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        {", ".join(f"{c} TEXT" + (" NOT NULL" if c in PK else "") for c in COLS)},
        source_url TEXT,
        fetched_at TIMESTAMPTZ,
        ingested_at TIMESTAMPTZ DEFAULT NOW(),
        PRIMARY KEY (schoolyear, ncessch)
    )""",
]


def parse_txt(data: str, source_url: str, fetched_at: datetime) -> list[dict[str, Any]]:
    """Rows of the pipe-delimited file as bronze records (text; empty -> None). A name holding a pipe is quoted
    ("Impact | Salish Sea Elementary"), so the file is read as quoted CSV. A row with the wrong number of fields, or no
    NCESSCH or school year, is skipped and counted by the caller."""
    out: list[dict[str, Any]] = []
    for parts in csv.reader(io.StringIO(data), delimiter="|", quotechar='"'):
        if not any(p.strip() for p in parts):
            continue
        if len(parts) != len(COLS):
            continue
        rec: dict[str, Any] = {
            c: (v.strip() or None) for c, v in zip(COLS, parts, strict=True)
        }
        if not rec["ncessch"] or not rec["schoolyear"]:
            continue
        rec["source_url"] = source_url
        rec["fetched_at"] = fetched_at
        out.append(rec)
    return out


def read_zip(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        return z.read(TXT_NAME).decode("utf-8-sig")


def fetch(cache_dir: Path = CACHE_DIR) -> tuple[Path, datetime]:
    """The cached zip and when it was fetched; downloads it once when it isn't there."""
    path = cache_dir / ZIP_NAME
    if path.exists():
        logger.info("Using cached {}", path)
        return path, datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    cache_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching {}", SOURCE_URL)
    resp = httpx.get(
        SOURCE_URL,
        headers={"User-Agent": USER_AGENT},
        timeout=300,
        follow_redirects=True,
    )
    resp.raise_for_status()
    zipfile.ZipFile(
        io.BytesIO(resp.content)
    )  # refuse anything that isn't a zip before keeping it
    path.write_bytes(resp.content)
    return path, datetime.now(UTC)


def _upsert():
    sets = ", ".join(f"{c}=EXCLUDED.{c}" for c in ALL_COLS if c not in PK)
    return text(
        f"INSERT INTO {TABLE} ({', '.join(ALL_COLS)}) VALUES ({', '.join(':' + c for c in ALL_COLS)}) "
        f"ON CONFLICT ({', '.join(PK)}) DO UPDATE SET {sets}, ingested_at = NOW()"
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Load the NCES EDGE public school geocodes (2024-25) into bronze"
    )
    p.add_argument(
        "--file",
        type=Path,
        help="Read this zip instead of the cached or downloaded one",
    )
    p.add_argument("--batch", type=int, default=5000)
    p.add_argument(
        "--dry-run", action="store_true", help="parse and report counts; write nothing"
    )
    a = p.parse_args(argv)

    if a.file:
        path, fetched_at = (
            a.file,
            datetime.fromtimestamp(a.file.stat().st_mtime, tz=UTC),
        )
    else:
        path, fetched_at = fetch()
    data = read_zip(path)
    lines = sum(1 for line in data.splitlines() if line.strip())
    recs = parse_txt(data, SOURCE_URL, fetched_at)
    with_point = sum(1 for r in recs if r["lat"] and r["lon"])
    logger.info(
        "{:,} schools parsed ({:,} lines skipped), {:,} with a point",
        len(recs),
        lines - len(recs),
        with_point,
    )
    if a.dry_run or not recs:
        return 0

    engine = get_engine()
    up = _upsert()
    with engine.begin() as cx:
        for stmt in DDL:
            cx.execute(text(stmt))
        for i in range(0, len(recs), a.batch):
            cx.execute(up, recs[i : i + a.batch])
    logger.success("Loaded {:,} rows into {}", len(recs), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
