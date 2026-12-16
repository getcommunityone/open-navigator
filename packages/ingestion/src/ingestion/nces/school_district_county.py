"""NCES EDGE school district to county relationship file -> bronze (#3513).

The NCES EDGE "School District Geographic Relationship Files" list, for every school district (LEA), each county its
land falls in, with the land area of that part. ``place_county`` (dbt) links a school district to one county only (the
county holding its point) because the warehouse holds no district boundaries; this file lets a district that crosses
a county line appear in every county it serves.

Input: a file already downloaded under ``data/cache/nces/relationship/`` (this loader makes no network call). The
LEA-to-county file is published as Excel (``grf<yy>_lea_county.xlsx``) or as text; ``.xlsx``, ``.csv`` and
pipe- or tab-delimited ``.txt`` are read. Column names change with the vintage (``NAME_LEA23``), so headers are matched
by name, case-insensitively, against the aliases below, and the loader stops with an error naming the columns it found
when a required one is missing; it never guesses a column.

Output: ``bronze.bronze_nces_school_district_county``, one row per (district geoid, county geoid), PK both:
    district_geoid          7-digit NCES LEAID (= the Census school district geoid)
    county_geoid            5-digit county FIPS
    land_area_m2            land area of the district inside that county, in square metres (LANDAREA is published in square miles)
    district_land_area_m2   the district's land area over all its counties (sum of its parts)
    vintage_year            text, raw (bronze keeps the source's form; staging casts to integer)
    source_url              where the file came from
    loaded_at

Usage:
    python -m ingestion.nces.school_district_county --file data/cache/nces/relationship/grf23_lea_county.xlsx
    python -m ingestion.nces.school_district_county --file <path> --vintage 2023 --dry-run

Configuration: NEON_DATABASE_URL_DEV / NEON_DATABASE_URL / DATABASE_URL via ``core_lib.db``.
Docs: web_docs/docs/development/weekly-edition-design.md ("County links").
"""

from __future__ import annotations

import argparse
import asyncio
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from loguru import logger

TABLE = "bronze.bronze_nces_school_district_county"
CACHE_DIR = Path("data/cache/nces/relationship")
#: The NCES EDGE page that publishes the relationship files.
DEFAULT_SOURCE_URL = "https://nces.ed.gov/programs/edge/Geographic/RelationshipFiles"

LEA_ALIASES = ("LEAID", "GEOID_LEA", "LEA_ID")
COUNTY_ALIASES = (
    "COUNTY",
    "CNTY",
    "COUNTYFP",
    "GEOID_COUNTY",
    "COUNTY_FIPS",
    "STCOFIPS",
    "STCOUNTY",
)
STATE_ALIASES = ("STATEFP", "STFIP", "FIPST", "STATE_FIPS")
LAND_ALIASES = (
    "LANDAREA",
    "AREALAND",
    "ALAND",
    "LAND_AREA",
    "AREALAND_PART",
    "LANDAREA_PART",
)
#: NCES publishes LANDAREA in square miles (GRF23: Tuscaloosa County, AL adds up to 1,321). The Census-style names are m2.
SQUARE_MILE_PREFIX = "LANDAREA"
M2_PER_SQUARE_MILE = 2_589_988.110336

DDL = (
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""
    CREATE TABLE IF NOT EXISTS {TABLE} (
        district_geoid         VARCHAR(7)  NOT NULL,
        county_geoid           VARCHAR(5)  NOT NULL,
        land_area_m2           BIGINT,
        district_land_area_m2  BIGINT,
        vintage_year           TEXT,
        source_url             TEXT        NOT NULL,
        loaded_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (district_geoid, county_geoid)
    )
    """,
)

UPSERT = f"""
INSERT INTO {TABLE} (district_geoid, county_geoid, land_area_m2, district_land_area_m2, vintage_year, source_url)
VALUES (:district_geoid, :county_geoid, :land_area_m2, :district_land_area_m2, :vintage_year, :source_url)
ON CONFLICT (district_geoid, county_geoid) DO UPDATE SET
    land_area_m2 = EXCLUDED.land_area_m2,
    district_land_area_m2 = EXCLUDED.district_land_area_m2,
    vintage_year = EXCLUDED.vintage_year,
    source_url = EXCLUDED.source_url,
    loaded_at = now()
"""


class LayoutError(ValueError):
    """The file doesn't have a column this loader needs."""


@dataclass(frozen=True)
class DistrictCountyRow:
    district_geoid: str
    county_geoid: str
    land_area_m2: int | None
    district_land_area_m2: int | None
    vintage_year: str | None
    source_url: str


def vintage_from_name(path: Path) -> str | None:
    """``grf23_lea_county.xlsx`` -> ``"2023"``. The NCES ``grfYY`` prefix wins over any other 4-digit year in the
    name (a download date, say). None when the name has neither."""
    name = path.name.lower()
    m = re.search(r"grf(\d{2})(?!\d)", name)
    if m:
        return f"20{m.group(1)}"
    m = re.search(r"(?<!\d)(20\d{2})(?!\d)", name)
    return m.group(1) if m else None


def read_table(path: Path) -> pd.DataFrame:
    """The file as strings, whatever its format."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":  # openpyxl, in requirements.txt
        return pd.read_excel(path, dtype=str)
    if suffix == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    head = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:1]
    sep = (
        "|" if head and "|" in head[0] else ("\t" if head and "\t" in head[0] else ",")
    )
    return pd.read_csv(
        path, sep=sep, dtype=str, keep_default_na=False, encoding="utf-8-sig"
    )


def _pick(columns: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    """The column named by an alias, exactly or with a vintage suffix (``AREALAND23``, ``GEOID_COUNTY2023``)."""
    for alias in aliases:
        if alias in columns:
            return columns[alias]
    for alias in aliases:
        pattern = re.compile(rf"^{re.escape(alias)}_?(?:\d{{2}}|\d{{4}})$")
        for name, original in columns.items():
            if pattern.match(name):
                return original
    return None


def _digits(value: object) -> str:
    s = (
        ""
        if value is None or (isinstance(value, float) and pd.isna(value))
        else str(value).strip()
    )
    s = s.removesuffix(".0")  # Excel read a code as a number
    return s if s.isdigit() else ""


def _area(value: object, scale: float = 1.0) -> int | None:
    s = (
        ""
        if value is None or (isinstance(value, float) and pd.isna(value))
        else str(value).strip().replace(",", "")
    )
    if not s:
        return None
    try:
        n = float(s)
    except ValueError:
        return None
    return round(n * scale) if n >= 0 else None


def parse(
    df: pd.DataFrame, *, vintage_year: str | None, source_url: str = DEFAULT_SOURCE_URL
) -> list[DistrictCountyRow]:
    """Rows for bronze, one per (district, county). Rows without a valid district or county code are dropped (logged).

    A county code of 3 digits or fewer is combined with the state column, and dropped when there is none; 4 or 5
    digits are used as the full FIPS. Several parts of
    the same district in the same county (the file can split by other geographies) are summed.
    """
    columns = {str(c).strip().upper(): c for c in df.columns}
    lea_col = _pick(columns, LEA_ALIASES)
    county_col = _pick(columns, COUNTY_ALIASES)
    state_col = _pick(columns, STATE_ALIASES)
    land_col = _pick(columns, LAND_ALIASES)
    missing = [
        n
        for n, c in (("district id (LEAID)", lea_col), ("county", county_col))
        if c is None
    ]
    if missing:
        raise LayoutError(
            f"missing {', '.join(missing)} column; the file has: {', '.join(map(str, df.columns))}"
        )
    if land_col is None:
        logger.warning(
            "no land area column found; land_area_m2 and district_land_area_m2 will be null"
        )

    in_square_miles = land_col is not None and str(land_col).strip().upper().startswith(SQUARE_MILE_PREFIX)
    scale = M2_PER_SQUARE_MILE if in_square_miles else 1.0
    parts: dict[tuple[str, str], int | None] = {}
    dropped = 0
    for rec in df.to_dict("records"):
        lea_digits = _digits(rec.get(lea_col))
        lea = lea_digits.zfill(7) if lea_digits else ""
        county = _digits(rec.get(county_col))
        if county and len(county) <= 3:
            # A county code inside its state: usable only with the state column, never padded into a wrong FIPS.
            state = _digits(rec.get(state_col)) if state_col is not None else ""
            county = state.zfill(2) + county.zfill(3) if state else ""
        elif county:
            county = county.zfill(5)  # 4 digits: Excel dropped the leading zero
        if len(lea) != 7 or len(county) != 5:
            dropped += 1
            continue
        area = _area(rec.get(land_col), scale) if land_col is not None else None
        key = (lea, county)
        if key in parts:
            prev = parts[key]
            parts[key] = None if prev is None or area is None else prev + area
        else:
            parts[key] = area
    if dropped:
        logger.warning(
            "dropped {:,} rows without a 7-digit district id and a 5-digit county code",
            dropped,
        )

    if not parts:
        raise LayoutError(
            f"no usable rows: all {dropped:,} lacked a 7-digit district id and a 5-digit county code "
            f"(columns used: {lea_col}, {county_col})"
        )

    totals: dict[str, int | None] = {}
    for (lea, _county), area in parts.items():
        if lea in totals:
            prev = totals[lea]
            totals[lea] = None if prev is None or area is None else prev + area
        else:
            totals[lea] = area

    return [
        DistrictCountyRow(lea, county, area, totals[lea], vintage_year, source_url)
        for (lea, county), area in sorted(parts.items())
    ]


def summarize(rows: list[DistrictCountyRow]) -> dict[str, int]:
    districts: dict[str, int] = {}
    for r in rows:
        districts[r.district_geoid] = districts.get(r.district_geoid, 0) + 1
    return {
        "rows": len(rows),
        "districts": len(districts),
        "districts_in_two_or_more_counties": sum(
            1 for n in districts.values() if n > 1
        ),
    }


async def load(rows: list[DistrictCountyRow], *, batch_size: int = 2_000) -> None:
    from core_lib.db import async_session
    from sqlalchemy import text

    async with async_session() as session:
        for stmt in DDL:
            await session.execute(text(stmt))
        upsert = text(UPSERT)
        for i in range(0, len(rows), batch_size):
            await session.execute(
                upsert, [r.__dict__ for r in rows[i : i + batch_size]]
            )
        await session.commit()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Load the NCES school district to county relationship file into bronze"
    )
    p.add_argument(
        "--file",
        type=Path,
        required=True,
        help=f"the downloaded file (usually under {CACHE_DIR}/)",
    )
    p.add_argument(
        "--vintage",
        help="the file's year (default: read from the file name, e.g. grf23 -> 2023)",
    )
    p.add_argument(
        "--source-url",
        default=DEFAULT_SOURCE_URL,
        help="where the file was downloaded from",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="parse and report counts; write nothing"
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.file.exists():
        logger.error(
            "file not found: {} (download it from {} first)",
            args.file,
            DEFAULT_SOURCE_URL,
        )
        return 2
    vintage = args.vintage or vintage_from_name(args.file)
    rows = parse(
        read_table(args.file), vintage_year=vintage, source_url=args.source_url
    )
    stats = summarize(rows)
    logger.info(
        "{rows:,} (district, county) rows for {districts:,} districts; {districts_in_two_or_more_counties:,} cross a "
        "county line",
        **stats,
    )
    if args.dry_run:
        return 0
    asyncio.run(load(rows))
    logger.success("loaded {:,} rows into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
