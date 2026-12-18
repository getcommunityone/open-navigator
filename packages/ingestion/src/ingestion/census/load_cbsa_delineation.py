"""Load the Census Bureau's metro and micro area (CBSA) delineation into bronze (#4468).

    python -m ingestion.census.load_cbsa_delineation              # July 2023 lists, downloaded once to data/cache
    python -m ingestion.census.load_cbsa_delineation --dry-run    # read and count, write nothing

Source: U.S. Census Bureau, Population Division, based on OMB Bulletin 23-01 (July 2023 delineations), public domain:
https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/

- List 1 (``list1_2023.xlsx``): one row per county in a metropolitan or micropolitan area, with its CBSA, metropolitan
  division, combined area and whether it is a central or outlying county. Lands in ``bronze.bronze_census_cbsa_county``.
- List 2 (``list2_2023.xlsx``): the principal cities of each area, in the file's order. Lands in
  ``bronze.bronze_census_cbsa_principal_city``.

Both are two files of about 1,900 and 1,300 rows. They are read with the standard library (an .xlsx is a zip of XML), so
no Excel package is needed. Rows are upserted on their keys, so a re-run changes nothing. dbt builds ``cbsa_county``.
"""

from __future__ import annotations

import argparse
import os
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree as ET

from loguru import logger

YEAR = 2023
BASE_URL = "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/{year}/delineation-files/"
CACHE_ROOT = Path(__file__).resolve().parents[5] / "data" / "cache" / "census" / "cbsa"
USER_AGENT = "open-navigator (civic data research; https://www.communityone.com/about)"

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

COUNTY_HEADER = [
    "CBSA Code",
    "Metropolitan Division Code",
    "CSA Code",
    "CBSA Title",
    "Metropolitan/Micropolitan Statistical Area",
    "Metropolitan Division Title",
    "CSA Title",
    "County/County Equivalent",
    "State Name",
    "FIPS State Code",
    "FIPS County Code",
    "Central/Outlying County",
]
CITY_HEADER = [
    "CBSA Code",
    "CBSA Title",
    "Metropolitan/Micropolitan Statistical Area",
    "Principal City Name",
    "FIPS State Code",
    "FIPS Place Code",
]

CREATE_SQL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_census_cbsa_county (
    delineation_year     integer NOT NULL,
    state_fips           varchar(2) NOT NULL,
    county_fips          varchar(3) NOT NULL,
    cbsa_code            varchar(5) NOT NULL,
    metro_division_code  varchar(5),
    csa_code             varchar(3),
    cbsa_title           text NOT NULL,
    cbsa_area_type       text NOT NULL,
    metro_division_title text,
    csa_title            text,
    county_name          text NOT NULL,
    state_name           text NOT NULL,
    central_outlying     text NOT NULL,
    source_url           text NOT NULL,
    loaded_at            timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (delineation_year, state_fips, county_fips)
);
CREATE TABLE IF NOT EXISTS bronze.bronze_census_cbsa_principal_city (
    delineation_year integer NOT NULL,
    cbsa_code        varchar(5) NOT NULL,
    state_fips       varchar(2) NOT NULL,
    place_fips       varchar(5) NOT NULL,
    list_order       integer NOT NULL,
    city_name        text NOT NULL,
    cbsa_title       text NOT NULL,
    cbsa_area_type   text NOT NULL,
    source_url       text NOT NULL,
    loaded_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (delineation_year, cbsa_code, state_fips, place_fips)
);
"""

COUNTY_UPSERT = """
INSERT INTO bronze.bronze_census_cbsa_county (
    delineation_year, state_fips, county_fips, cbsa_code, metro_division_code, csa_code, cbsa_title, cbsa_area_type,
    metro_division_title, csa_title, county_name, state_name, central_outlying, source_url
) VALUES %s
ON CONFLICT (delineation_year, state_fips, county_fips) DO UPDATE SET
    cbsa_code = EXCLUDED.cbsa_code, metro_division_code = EXCLUDED.metro_division_code, csa_code = EXCLUDED.csa_code,
    cbsa_title = EXCLUDED.cbsa_title, cbsa_area_type = EXCLUDED.cbsa_area_type,
    metro_division_title = EXCLUDED.metro_division_title, csa_title = EXCLUDED.csa_title,
    county_name = EXCLUDED.county_name, state_name = EXCLUDED.state_name,
    central_outlying = EXCLUDED.central_outlying, source_url = EXCLUDED.source_url, loaded_at = now()
"""

CITY_UPSERT = """
INSERT INTO bronze.bronze_census_cbsa_principal_city (
    delineation_year, cbsa_code, state_fips, place_fips, list_order, city_name, cbsa_title, cbsa_area_type, source_url
) VALUES %s
ON CONFLICT (delineation_year, cbsa_code, state_fips, place_fips) DO UPDATE SET
    list_order = EXCLUDED.list_order, city_name = EXCLUDED.city_name, cbsa_title = EXCLUDED.cbsa_title,
    cbsa_area_type = EXCLUDED.cbsa_area_type, source_url = EXCLUDED.source_url, loaded_at = now()
"""


def xlsx_rows(path: Path) -> Iterator[list[str | None]]:
    """Every row of the first sheet as a list of cell texts, columns A onward, blanks as None."""
    with zipfile.ZipFile(path) as book:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in book.namelist():
            for item in ET.fromstring(book.read("xl/sharedStrings.xml")).iter(
                f"{_NS}si"
            ):
                shared.append("".join(t.text or "" for t in item.iter(f"{_NS}t")))
        sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
    for row in sheet.iter(f"{_NS}row"):
        cells: dict[int, str | None] = {}
        for cell in row.findall(f"{_NS}c"):
            letters = re.match(r"[A-Z]+", cell.get("r", "")).group(0)
            index = 0
            for ch in letters:
                index = index * 26 + (ord(ch) - 64)
            kind = cell.get("t")
            value = cell.find(f"{_NS}v")
            if kind == "s" and value is not None:
                text = shared[int(value.text)]
            elif kind == "inlineStr":
                text = "".join(t.text or "" for t in cell.iter(f"{_NS}t"))
            else:
                text = value.text if value is not None else None
            cells[index - 1] = (
                text.strip() if isinstance(text, str) and text.strip() else None
            )
        width = max(cells) + 1 if cells else 0
        yield [cells.get(i) for i in range(width)]


def _table(path: Path, header: list[str]) -> Iterator[list[str | None]]:
    """The rows under the header row, until the first row that isn't data (a blank row or the notes below the table)."""
    seen_header = False
    for row in xlsx_rows(path):
        padded = row + [None] * (len(header) - len(row))
        if not seen_header:
            if padded[: len(header)] == header:
                seen_header = True
            continue
        # the table ends at a blank row or at the notes under it: every data row opens with a 5-digit CBSA code
        if not re.fullmatch(r"\d{5}", padded[0] or ""):
            break
        yield padded[: len(header)]
    if not seen_header:
        raise ValueError(f"{path.name}: header row not found; the file layout changed")


def _area_type(raw: str) -> str:
    if raw.startswith("Metropolitan"):
        return "metropolitan"
    if raw.startswith("Micropolitan"):
        return "micropolitan"
    raise ValueError(f"unknown area type: {raw!r}")


def county_rows(path: Path, year: int, source_url: str) -> list[tuple]:
    rows = []
    for r in _table(path, COUNTY_HEADER):
        (
            cbsa,
            division,
            csa,
            title,
            kind,
            div_title,
            csa_title,
            county,
            state,
            st_fips,
            co_fips,
            central,
        ) = r
        rows.append(
            (
                year,
                st_fips.zfill(2),
                co_fips.zfill(3),
                cbsa,
                division,
                csa,
                title,
                _area_type(kind),
                div_title,
                csa_title,
                county,
                state,
                central.lower(),
                source_url,
            )
        )
    return rows


def principal_city_rows(path: Path, year: int, source_url: str) -> list[tuple]:
    rows = []
    for order, r in enumerate(_table(path, CITY_HEADER), start=1):
        cbsa, title, kind, city, st_fips, place_fips = r
        rows.append(
            (
                year,
                cbsa,
                st_fips.zfill(2),
                place_fips.zfill(5),
                order,
                city,
                title,
                _area_type(kind),
                source_url,
            )
        )
    return rows


def ensure_file(cache_root: Path, year: int, name: str) -> tuple[Path, str]:
    """The cached file and its source URL; downloaded once, politely, when it isn't cached."""
    url = BASE_URL.format(year=year) + name
    path = cache_root / name
    if not path.exists():
        import requests

        cache_root.mkdir(parents=True, exist_ok=True)
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=60)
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
        "--year",
        type=int,
        default=YEAR,
        help="Delineation year (default 2023, the current one).",
    )
    parser.add_argument("--cache-root", type=Path, default=CACHE_ROOT)
    parser.add_argument(
        "--dry-run", action="store_true", help="Read the files, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    county_path, county_url = ensure_file(
        args.cache_root, args.year, f"list1_{args.year}.xlsx"
    )
    city_path, city_url = ensure_file(
        args.cache_root, args.year, f"list2_{args.year}.xlsx"
    )
    counties = county_rows(county_path, args.year, county_url)
    cities = principal_city_rows(city_path, args.year, city_url)
    logger.info(
        "{} delineation: {:,} counties in {:,} areas; {:,} principal cities",
        args.year,
        len(counties),
        len({c[3] for c in counties}),
        len(cities),
    )
    if args.dry_run:
        logger.success("Dry run: files read; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        execute_values(cur, COUNTY_UPSERT, counties, page_size=500)
        execute_values(cur, CITY_UPSERT, cities, page_size=500)
        conn.commit()
    logger.success(
        "Loaded the {} CBSA delineation: {:,} counties, {:,} principal cities",
        args.year,
        len(counties),
        len(cities),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
