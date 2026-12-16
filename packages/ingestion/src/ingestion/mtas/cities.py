"""The MTAS city directory: every Tennessee city's city hall address, office hours and county, into bronze (#2748).

The University of Tennessee's Municipal Technical Advisory Service (MTAS) publishes, for all of Tennessee's cities and
towns, the city hall address, ZIP, office hours, certified population, county and grand division, as one CSV export
(``SOURCE_URL``, 345 rows on 2026-12-09). MTAS notes that it does not verify what municipalities send, so the data is
credited to MTAS with that note wherever it is shown.

This loader reads the copy cached at ``data/cache/state_directories/TN/saved/mtas-cities.csv`` (fetched once with the
honest open-navigator user agent), or, with ``--fetch``, makes one request for the CSV with that user agent and saves
it there first. It lands every row in ``bronze.bronze_mtas_city`` (PK ``city``) with the source URL and the fetch date.
Re-runs refresh rows in place; nothing is dropped.

    python -m ingestion.mtas.cities --dry-run
    python -m ingestion.mtas.cities
    python -m ingestion.mtas.cities --fetch
"""

from __future__ import annotations

import argparse
import csv
import io
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

SOURCE_URL = "https://www.mtas.tennessee.edu/mtas_api/v1/csv/city"
ATTRIBUTION = "University of Tennessee Municipal Technical Advisory Service (MTAS). MTAS does not verify the data municipalities provide."
TABLE = "bronze.bronze_mtas_city"
CACHE_PATH = Path("data/cache/state_directories/TN/saved/mtas-cities.csv")
EXPECTED_COLUMNS = (
    "City",
    "Address",
    "Zip",
    "Office Hours",
    "Population",
    "County",
    "Grand Division",
)

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    city           text        PRIMARY KEY,
    address        text,
    zip            text,
    office_hours   text,
    population     integer,
    county         text,
    grand_division text,
    source_url     text        NOT NULL,
    fetched_at     timestamptz NOT NULL,
    loaded_at      timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (city, address, zip, office_hours, population, county, grand_division, source_url, fetched_at)
VALUES (%(city)s, %(address)s, %(zip)s, %(office_hours)s, %(population)s, %(county)s, %(grand_division)s,
        %(source_url)s, %(fetched_at)s)
ON CONFLICT (city) DO UPDATE SET
    address = EXCLUDED.address, zip = EXCLUDED.zip, office_hours = EXCLUDED.office_hours,
    population = EXCLUDED.population, county = EXCLUDED.county, grand_division = EXCLUDED.grand_division,
    source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at, loaded_at = now()
"""


@dataclass(frozen=True)
class MtasCity:
    city: str
    address: str | None
    zip: str | None
    office_hours: str | None
    population: int | None
    county: str | None
    grand_division: str | None
    source_url: str
    fetched_at: datetime


def _clean(v: str | None) -> str | None:
    s = re.sub(r"\s+", " ", (v or "")).strip()
    return s or None


def _population(v: str | None) -> int | None:
    digits = re.sub(r"[,\s]", "", v or "")
    return int(digits) if digits.isdigit() else None


def _zip(v: str | None) -> str | None:
    """A ZIP as text, keeping a leading zero; a ZIP+4 stays whole."""
    s = _clean(v)
    if s and re.fullmatch(r"\d{4}", s):  # a spreadsheet dropped the leading zero
        s = "0" + s
    return s


def parse_csv(
    text: str, *, fetched_at: datetime, source_url: str = SOURCE_URL
) -> list[MtasCity]:
    """The rows of the MTAS export, one per city as published. Rows with no city name are skipped; a city listed twice
    keeps its first row. Raises ValueError if the export's columns change, so a new layout is never loaded silently."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = tuple(c.strip() for c in (reader.fieldnames or ()))
    missing = [c for c in EXPECTED_COLUMNS if c not in cols]
    if missing:
        raise ValueError(f"MTAS export is missing columns {missing}; got {list(cols)}")
    out: list[MtasCity] = []
    seen: set[str] = set()
    for raw in reader:
        row = {k.strip(): v for k, v in raw.items() if k}
        city = _clean(row.get("City"))
        if not city or city.lower() in seen:
            continue
        seen.add(city.lower())
        out.append(
            MtasCity(
                city=city,
                address=_clean(row.get("Address")),
                zip=_zip(row.get("Zip")),
                office_hours=_clean(row.get("Office Hours")),
                population=_population(row.get("Population")),
                county=_clean(row.get("County")),
                grand_division=_clean(row.get("Grand Division")),
                source_url=source_url,
                fetched_at=fetched_at,
            )
        )
    return out


def fetch_csv(dest: Path, *, timeout: float = 60.0) -> str:
    """One request for the export, as open-navigator, saved to ``dest``. A 403 or 429 raises (stop, don't retry)."""
    import urllib.request

    from core_lib.http.user_agent import USER_AGENT

    req = urllib.request.Request(
        SOURCE_URL, headers={"User-Agent": USER_AGENT, "Accept": "text/csv"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8-sig")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text, encoding="utf-8")
    return text


def upsert(conn, rows: Iterable[MtasCity]) -> int:
    rows = list(rows)
    with conn.cursor() as cur:
        cur.execute(DDL)
        for r in rows:
            cur.execute(UPSERT_SQL, asdict(r))
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument(
        "--csv", default="", help=f"read this file (default: <repo>/{CACHE_PATH})"
    )
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="fetch the export once (open-navigator UA) and cache it first",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="parse and report; write nothing"
    )
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    path = Path(args.csv) if args.csv else repo_root() / CACHE_PATH
    if args.fetch:
        text = fetch_csv(path)
        fetched_at = datetime.now(UTC)
        logger.info("Fetched {} -> {}", SOURCE_URL, path)
    else:
        if not path.exists():
            raise SystemExit(f"No cached export at {path}; pass --fetch or --csv")
        text = path.read_text(encoding="utf-8-sig")
        fetched_at = datetime.fromtimestamp(path.stat().st_mtime, UTC)
    rows = parse_csv(text, fetched_at=fetched_at)
    logger.info(
        "{:,} MTAS cities parsed ({:,} with an address, {:,} with office hours)",
        len(rows),
        sum(1 for r in rows if r.address),
        sum(1 for r in rows if r.office_hours),
    )
    if args.dry_run:
        return 0
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        n = upsert(conn, rows)
    finally:
        conn.close()
    logger.success("{:,} rows -> {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
