"""Load the Census Bureau's population estimates for towns, townships and cities into bronze (#4468).

    python -m ingestion.census.load_subcounty_population              # vintage 2025, downloaded once to data/cache
    python -m ingestion.census.load_subcounty_population --dry-run    # read and count, write nothing

Source: U.S. Census Bureau, Population Estimates Program, "City and Town Population Totals" (``sub-est<vintage>.csv``,
public domain): https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/

The file has one row per summary level. Two are kept:

- ``061``: minor civil divisions (towns and townships), keyed by state, county and county subdivision FIPS, the 10-digit
  GEOID our towns carry. Our townships have no population otherwise (the ACS table holds places only).
- ``162``: incorporated places (cities), keyed by state and place FIPS (7 digits).

Each row lands in ``bronze.bronze_census_subcounty_population`` with the estimate for the vintage's last year (July 1)
and the April 2020 base, upserted on (vintage, sumlev, geoid), so a re-run changes nothing.
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

from loguru import logger

VINTAGE = 2025
URL = "https://www2.census.gov/programs-surveys/popest/datasets/2020-{vintage}/cities/totals/sub-est{vintage}.csv"
CACHE_ROOT = (
    Path(__file__).resolve().parents[5] / "data" / "cache" / "census" / "popest"
)
USER_AGENT = "open-navigator (civic data research; https://www.communityone.com/about)"
KEPT_LEVELS = {"061", "162"}

CREATE_SQL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_census_subcounty_population (
    vintage              integer NOT NULL,
    sumlev               varchar(3) NOT NULL,
    geoid                varchar(10) NOT NULL,
    name                 text NOT NULL,
    state_name           text NOT NULL,
    funcstat             varchar(1),
    population           bigint,
    estimate_year        integer NOT NULL,
    estimates_base_2020  bigint,
    source_url           text NOT NULL,
    loaded_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (vintage, sumlev, geoid)
);
"""

UPSERT_SQL = """
INSERT INTO bronze.bronze_census_subcounty_population (
    vintage, sumlev, geoid, name, state_name, funcstat, population, estimate_year, estimates_base_2020, source_url
) VALUES %s
ON CONFLICT (vintage, sumlev, geoid) DO UPDATE SET
    name = EXCLUDED.name, state_name = EXCLUDED.state_name, funcstat = EXCLUDED.funcstat,
    population = EXCLUDED.population, estimate_year = EXCLUDED.estimate_year,
    estimates_base_2020 = EXCLUDED.estimates_base_2020, source_url = EXCLUDED.source_url, loaded_at = now()
"""


def _count(value: str | None) -> int | None:
    """A population figure, or None when the cell is empty or not a number (never 0 for unknown)."""
    text = (value or "").strip()
    return int(text) if text.isdigit() else None


def geoid_for(row: dict[str, str]) -> str | None:
    """The GEOID our jurisdictions carry: state+county+cousub for a town, state+place for a city."""
    level = row["SUMLEV"]
    if level == "061":
        return row["STATE"].zfill(2) + row["COUNTY"].zfill(3) + row["COUSUB"].zfill(5)
    if level == "162":
        return row["STATE"].zfill(2) + row["PLACE"].zfill(5)
    return None


def population_rows(path: Path, vintage: int, source_url: str) -> list[tuple]:
    """The kept rows as tuples for UPSERT_SQL. The estimate is the vintage year's (POPESTIMATE<vintage>)."""
    column = f"POPESTIMATE{vintage}"
    rows: dict[tuple[str, str], tuple] = {}
    with path.open(newline="", encoding="latin-1") as handle:
        reader = csv.DictReader(handle)
        if column not in (reader.fieldnames or []):
            raise ValueError(
                f"{path.name}: no {column} column; the file layout changed"
            )
        for row in reader:
            if row["SUMLEV"] not in KEPT_LEVELS:
                continue
            geoid = geoid_for(row)
            rows[(row["SUMLEV"], geoid)] = (
                vintage,
                row["SUMLEV"],
                geoid,
                row["NAME"].strip(),
                row["STNAME"].strip(),
                (row.get("FUNCSTAT") or "").strip() or None,
                _count(row[column]),
                vintage,
                _count(row.get("ESTIMATESBASE2020")),
                source_url,
            )
    return list(rows.values())


def ensure_file(cache_root: Path, vintage: int) -> tuple[Path, str]:
    """The cached file and its source URL; downloaded once, politely, when it isn't cached."""
    url = URL.format(vintage=vintage)
    path = cache_root / f"sub-est{vintage}.csv"
    if not path.exists():
        import requests

        cache_root.mkdir(parents=True, exist_ok=True)
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=120)
        response.raise_for_status()
        path.write_bytes(response.content)
        logger.info("Downloaded {} ({:,} bytes)", url, len(response.content))
    return path, url


def _dsn(explicit: str | None = None) -> str:
    """``--dsn``, else a Postgres ``OPEN_NAVIGATOR_DATABASE_URL``/``DATABASE_URL``. Neon variables are never read."""
    if explicit and explicit.strip():
        return explicit.strip()
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "DATABASE_URL"):
        url = (os.environ.get(var) or "").strip()
        if url.startswith(("postgresql://", "postgres://")):
            return url
    raise RuntimeError(
        "No local database URL configured: pass --dsn or set OPEN_NAVIGATOR_DATABASE_URL."
    )


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--vintage", type=int, default=VINTAGE, help="Estimates vintage (default 2025)."
    )
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument(
        "--dry-run", action="store_true", help="Read the file, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    path, url = ensure_file(args.cache_root, args.vintage)
    rows = population_rows(path, args.vintage, url)
    towns = sum(1 for r in rows if r[1] == "061")
    logger.info(
        "Vintage {}: {:,} towns and townships, {:,} cities",
        args.vintage,
        towns,
        len(rows) - towns,
    )
    if args.dry_run:
        logger.success("Dry run: file read; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        execute_values(cur, UPSERT_SQL, rows, page_size=1000)
        conn.commit()
    logger.success("Loaded {:,} population rows (vintage {})", len(rows), args.vintage)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
