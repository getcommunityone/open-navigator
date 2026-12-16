"""USDA Rural-Urban Continuum Codes 2023 into bronze (#1260).

Epic #1232 splits data center comments by rural vs urban counties. The source is the USDA Economic Research Service's
Rural-Urban Continuum Codes (RUCC) 2023 (``SOURCE_URL``): one code from 1 (metro, 1 million people or more) to 9
(nonmetro, under 5,000 urban people, not adjacent to a metro area) per county, with its 2020 population and description.

ERS has published the file in two layouts, and this loader reads either:

- **long:** ``FIPS, State, County_Name, Attribute, Value`` with ``Attribute`` one of ``Population_2020``, ``RUCC_2023``,
  ``Description``;
- **wide:** ``FIPS, State, County_Name, Population_2020, RUCC_2023, Description``.

Any other layout raises, so a changed file is never loaded silently. It reads the copy a person downloaded to
``data/cache/usda/Ruralurbancontinuumcodes2023.csv`` (or ``--csv``) and upserts ``bronze.bronze_usda_rucc`` (PK
``county_fips``) with the source URL and file name.

    python -m ingestion.usda.rucc --dry-run
    python -m ingestion.usda.rucc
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

SOURCE_URL = "https://www.ers.usda.gov/data-products/rural-urban-continuum-codes"
TABLE = "bronze.bronze_usda_rucc"
CACHE_PATH = Path("data/cache/usda/Ruralurbancontinuumcodes2023.csv")
ID_COLUMNS = ("FIPS", "State", "County_Name")
LONG_COLUMNS = ("Attribute", "Value")
WIDE_COLUMNS = ("Population_2020", "RUCC_2023", "Description")

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    county_fips      text        PRIMARY KEY,
    state            text,
    county_name      text,
    population_2020  integer,
    rucc_2023        smallint,
    description      text,
    source_url       text        NOT NULL,
    source_file      text        NOT NULL,
    loaded_at        timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (county_fips, state, county_name, population_2020, rucc_2023, description, source_url, source_file)
VALUES (%(county_fips)s, %(state)s, %(county_name)s, %(population_2020)s, %(rucc_2023)s, %(description)s,
        %(source_url)s, %(source_file)s)
ON CONFLICT (county_fips) DO UPDATE SET
    state = EXCLUDED.state, county_name = EXCLUDED.county_name, population_2020 = EXCLUDED.population_2020,
    rucc_2023 = EXCLUDED.rucc_2023, description = EXCLUDED.description, source_url = EXCLUDED.source_url,
    source_file = EXCLUDED.source_file, loaded_at = now()
"""


@dataclass(frozen=True)
class RuccRow:
    county_fips: str
    state: str | None
    county_name: str | None
    population_2020: int | None
    rucc_2023: int | None
    description: str | None
    source_url: str
    source_file: str


def _clean(v: str | None) -> str | None:
    s = re.sub(r"\s+", " ", v or "").strip()
    return s or None


def _int(v: str | None) -> int | None:
    s = (_clean(v) or "").replace(",", "")
    return int(float(s)) if re.fullmatch(r"\d+(\.0+)?", s) else None


def _rucc(v: str | None) -> int | None:
    n = _int(v)
    return n if n is not None and 1 <= n <= 9 else None


def _fips(v: str | None) -> str | None:
    s = re.sub(r"\.0+$", "", _clean(v) or "")
    return s.zfill(5) if s.isdigit() and len(s) <= 5 else None


def parse_csv(
    text: str, *, source_file: str, source_url: str = SOURCE_URL
) -> list[RuccRow]:
    """One row per county FIPS from either ERS layout. A code outside 1-9 is kept as None, never guessed."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = tuple(c.strip() for c in (reader.fieldnames or ()))
    if not all(c in cols for c in ID_COLUMNS):
        raise ValueError(
            f"RUCC file is missing {[c for c in ID_COLUMNS if c not in cols]}; got {list(cols)}"
        )
    if all(c in cols for c in LONG_COLUMNS):
        layout = "long"
    elif all(c in cols for c in WIDE_COLUMNS):
        layout = "wide"
    else:
        raise ValueError(
            f"RUCC file is neither the long nor the wide layout; got {list(cols)}"
        )

    merged: dict[str, dict[str, str | None]] = {}
    order: list[str] = []
    for raw in reader:
        row = {k.strip(): v for k, v in raw.items() if k}
        fips = _fips(row.get("FIPS"))
        if not fips:
            continue
        if fips not in merged:
            merged[fips] = {
                "State": _clean(row.get("State")),
                "County_Name": _clean(row.get("County_Name")),
            }
            order.append(fips)
        if layout == "long":
            attr = _clean(row.get("Attribute"))
            if attr in WIDE_COLUMNS:
                merged[fips][attr] = row.get("Value")
        else:
            for c in WIDE_COLUMNS:
                merged[fips][c] = row.get(c)
    return [
        RuccRow(
            county_fips=f,
            state=merged[f]["State"],
            county_name=merged[f]["County_Name"],
            population_2020=_int(merged[f].get("Population_2020")),
            rucc_2023=_rucc(merged[f].get("RUCC_2023")),
            description=_clean(merged[f].get("Description")),
            source_url=source_url,
            source_file=source_file,
        )
        for f in order
    ]


def upsert(conn, rows: Iterable[RuccRow]) -> int:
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
        "--dry-run", action="store_true", help="parse and report; write nothing"
    )
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    path = Path(args.csv) if args.csv else repo_root() / CACHE_PATH
    if not path.exists():
        raise SystemExit(
            f"No file at {path}; download it from {SOURCE_URL} first, or pass --csv"
        )
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:  # older ERS files are Latin-1 ("Doña Ana")
        text = raw.decode("latin-1")
    rows = parse_csv(text, source_file=path.name)
    logger.info(
        "{:,} counties parsed ({:,} with a RUCC 2023 code)",
        len(rows),
        sum(1 for r in rows if r.rucc_2023),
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
