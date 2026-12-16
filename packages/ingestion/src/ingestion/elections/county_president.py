"""County presidential returns (MIT Election Data and Science Lab) into bronze (#1260).

Epic #1232 splits data center comments by red vs blue counties (the 2024 presidential margin). The source is the MIT
Election Data and Science Lab's "County Presidential Election Returns 2000-2024" (Harvard Dataverse,
``SOURCE_URL``), one CSV with one row per county, candidate and vote mode:

    year, state, state_po, county_name, county_fips, office, candidate, party, candidatevotes, totalvotes, version, mode

This loader reads the copy a person downloaded to ``data/cache/elections/countypres_2000-2024.csv`` (or ``--csv``) and
lands the rows of the chosen years (default 2024) in ``bronze.bronze_mit_county_president`` as published, with the
source URL and file name. Some states report by vote mode (ELECTION DAY, EARLY, ABSENTEE ...) instead of TOTAL: bronze
keeps every row and staging decides how to sum them. A year is replaced whole on re-run; other years are untouched.

    python -m ingestion.elections.county_president --dry-run
    python -m ingestion.elections.county_president --years 2024
"""

from __future__ import annotations

import argparse
import csv
import io
import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from loguru import logger

SOURCE_URL = "https://doi.org/10.7910/DVN/VOQCHQ"
TABLE = "bronze.bronze_mit_county_president"
CACHE_PATH = Path("data/cache/elections/countypres_2000-2024.csv")
EXPECTED_COLUMNS = (
    "year", "state", "state_po", "county_name", "county_fips", "office",
    "candidate", "party", "candidatevotes", "totalvotes", "mode",
)  # fmt: skip

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    year            integer     NOT NULL,
    state           text,
    state_po        text,
    county_name     text,
    county_fips     text,
    office          text,
    candidate       text,
    party           text,
    candidatevotes  bigint,
    totalvotes      bigint,
    version         text,
    mode            text,
    source_url      text        NOT NULL,
    source_file     text        NOT NULL,
    loaded_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS bronze_mit_county_president_year_fips ON {TABLE} (year, county_fips);
"""

INSERT_SQL = f"""
INSERT INTO {TABLE} (year, state, state_po, county_name, county_fips, office, candidate, party, candidatevotes,
                     totalvotes, version, mode, source_url, source_file)
VALUES (%(year)s, %(state)s, %(state_po)s, %(county_name)s, %(county_fips)s, %(office)s, %(candidate)s, %(party)s,
        %(candidatevotes)s, %(totalvotes)s, %(version)s, %(mode)s, %(source_url)s, %(source_file)s)
"""


@dataclass(frozen=True)
class CountyPresidentRow:
    year: int
    state: str | None
    state_po: str | None
    county_name: str | None
    county_fips: str | None
    office: str | None
    candidate: str | None
    party: str | None
    candidatevotes: int | None
    totalvotes: int | None
    version: str | None
    mode: str | None
    source_url: str
    source_file: str


def _clean(v: str | None) -> str | None:
    s = re.sub(r"\s+", " ", v or "").strip()
    return None if not s or s.upper() == "NA" else s


def _int(v: str | None) -> int | None:
    s = (_clean(v) or "").replace(",", "")
    if re.fullmatch(r"-?\d+(\.0+)?", s):
        return int(float(s))
    return None


def county_fips(v: str | None) -> str | None:
    """5-digit county FIPS as text: '1001' or '1001.0' -> '01001'. Blank, NA or a non-county code -> None."""
    s = _clean(v)
    if not s:
        return None
    s = re.sub(r"\.0+$", "", s)
    if not s.isdigit() or len(s) > 5:
        return None
    return s.zfill(5)


def parse_csv(
    text: str, *, years: Iterable[int], source_file: str, source_url: str = SOURCE_URL
) -> list[CountyPresidentRow]:
    """The rows of the chosen years, as published. Raises ValueError if the file's columns change."""
    want = {int(y) for y in years}
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = tuple(c.strip() for c in (reader.fieldnames or ()))
    missing = [c for c in EXPECTED_COLUMNS if c not in cols]
    if missing:
        raise ValueError(
            f"County presidential file is missing columns {missing}; got {list(cols)}"
        )
    out: list[CountyPresidentRow] = []
    for raw in reader:
        row = {k.strip(): v for k, v in raw.items() if k}
        year = _int(row.get("year"))
        if year is None or year not in want:
            continue
        out.append(
            CountyPresidentRow(
                year=year,
                state=_clean(row.get("state")),
                state_po=(_clean(row.get("state_po")) or "").upper() or None,
                county_name=_clean(row.get("county_name")),
                county_fips=county_fips(row.get("county_fips")),
                office=_clean(row.get("office")),
                candidate=_clean(row.get("candidate")),
                party=_clean(row.get("party")),
                candidatevotes=_int(row.get("candidatevotes")),
                totalvotes=_int(row.get("totalvotes")),
                version=_clean(row.get("version")),
                mode=_clean(row.get("mode")),
                source_url=source_url,
                source_file=source_file,
            )
        )
    return out


def replace_years(
    conn, rows: Iterable[CountyPresidentRow], years: Iterable[int]
) -> int:
    """Replace the given years whole (delete, then insert), in one transaction."""
    rows = list(rows)
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            f"DELETE FROM {TABLE} WHERE year = ANY(%s)",
            (sorted({int(y) for y in years}),),
        )
        for r in rows:
            cur.execute(INSERT_SQL, asdict(r))
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument(
        "--csv", default="", help=f"read this file (default: <repo>/{CACHE_PATH})"
    )
    ap.add_argument(
        "--years",
        default="2024",
        help="comma-separated election years to load (default 2024)",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="parse and report; write nothing"
    )
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    years = [int(y) for y in args.years.split(",") if y.strip()]
    path = Path(args.csv) if args.csv else repo_root() / CACHE_PATH
    if not path.exists():
        raise SystemExit(
            f"No file at {path}; download it from {SOURCE_URL} first, or pass --csv"
        )
    rows = parse_csv(
        path.read_text(encoding="utf-8-sig"), years=years, source_file=path.name
    )
    counties = {r.county_fips for r in rows if r.county_fips}
    logger.info(
        "{:,} rows for {} ({:,} counties, {:,} rows with no county FIPS)",
        len(rows),
        years,
        len(counties),
        sum(1 for r in rows if not r.county_fips),
    )
    if args.dry_run:
        return 0
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        n = replace_years(conn, rows, years)
    finally:
        conn.close()
    logger.success("{:,} rows -> {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
