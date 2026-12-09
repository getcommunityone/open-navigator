"""Load the Census 2022 Government Units list (every US government) into bronze.

    python -m ingestion.census.government_units
    python -m ingestion.census.government_units --dry-run

Source: U.S. Census Bureau, 2022 Census of Governments, "Government Units" list
(public domain, no key):
https://www2.census.gov/programs-surveys/gus/datasets/2022/govt_units_2022.ZIP
One workbook with four sheets: General Purpose (states, counties, municipalities,
townships), Special District, School District and DEP School Dist (school systems
run by another government). Each row has the Census government id, name, mailing
address, the office's title (no person names), website, FIPS codes and, by sheet,
population, function or enrollment.

The workbook is read with the standard library (zipfile + ElementTree), so no new
dependency. A unit with no 14-digit id (36 special districts new in 2022) is keyed
`pid6_<CENSUS_ID_PID6>`. Bronze keeps the values as given; typing and the jurisdiction match are
done in dbt (#2872).
"""

from __future__ import annotations

import argparse
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine

URL = "https://www2.census.gov/programs-surveys/gus/datasets/2022/govt_units_2022.ZIP"
SOURCE_YEAR = 2022
USER_AGENT = "open-navigator (civic data research; https://github.com/getcommunityone/open-navigator)"
CACHE_DIR = Path("data/cache/census_gov_units/2022")
TABLE = "bronze.bronze_census_government_unit"

# Workbook sheet name -> our `sheet` value.
SHEETS = {
    "General Purpose": "general_purpose",
    "Special District": "special_district",
    "School District": "school_district",
    "DEP School Dist": "dependent_school_district",
}

# Workbook header -> bronze column. A sheet lacking a header leaves the column null.
HEADER_MAP = {
    "CENSUS_ID_GIDID": "census_gov_id",
    "CENSUS_ID_PID6": "census_pid6",
    "UNIT_NAME": "unit_name",
    "UNIT_TYPE": "unit_type",
    "FUNCTION_NAME": "function_name",
    "TITLE": "contact_title",
    "ADDRESS1": "address1",
    "ADDRESS2": "address2",
    "CITY": "city",
    "STATE": "state_code",
    "ZIP": "zip",
    "ZIP4": "zip4",
    "WEB_ADDRESS": "web_address",
    "POPULATION": "population",
    "POPULATION_YEAR": "population_year",
    "ENROLLMENT": "enrollment",
    "ENROLLMENT_YEAR": "enrollment_year",
    "SCHOOL_LEVEL_DESCRIPTION": "school_level",
    "FIPS_STATE": "fips_state",
    "FIPS_COUNTY": "fips_county",
    "FIPS_PLACE": "fips_place",
    "COUNTY_AREA_NAME": "county_area_name",
    "IS_ACTIVE": "is_active",
}

COLS = ["census_gov_id", "sheet", *[c for c in HEADER_MAP.values() if c != "census_gov_id"], "source_year"]

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        census_gov_id TEXT PRIMARY KEY,
        sheet TEXT NOT NULL,
        census_pid6 TEXT,
        unit_name TEXT,
        unit_type TEXT,
        function_name TEXT,
        contact_title TEXT,
        address1 TEXT,
        address2 TEXT,
        city TEXT,
        state_code TEXT,
        zip TEXT,
        zip4 TEXT,
        web_address TEXT,
        population TEXT,
        population_year TEXT,
        enrollment TEXT,
        enrollment_year TEXT,
        school_level TEXT,
        fips_state TEXT,
        fips_county TEXT,
        fips_place TEXT,
        county_area_name TEXT,
        is_active BOOLEAN,
        source_year INTEGER NOT NULL,
        ingested_at TIMESTAMP DEFAULT NOW()
    )""",
]

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_PR = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def _text(el: ET.Element) -> str:
    return "".join(t.text or "" for t in el.iter(f"{_M}t"))


def _shared_strings(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    return [_text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(f"{_M}si")]


def sheet_paths(z: zipfile.ZipFile) -> dict[str, str]:
    """Sheet name -> worksheet path inside the zip, through the workbook relationships."""
    rels = {
        r.get("Id"): r.get("Target")
        for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).findall(f"{_PR}Relationship")
    }
    out = {}
    for s in ET.fromstring(z.read("xl/workbook.xml")).find(f"{_M}sheets"):
        target = rels[s.get(f"{_R}id")].lstrip("/")
        out[s.get("name")] = target if target.startswith("xl/") else f"xl/{target}"
    return out


def sheet_rows(z: zipfile.ZipFile, path: str, strings: list[str]) -> list[dict[str, str | None]]:
    """Rows of one worksheet as dicts keyed by the first row's headers."""
    grid: list[dict[str, str | None]] = []
    for r in ET.fromstring(z.read(path)).find(f"{_M}sheetData"):
        row: dict[str, str | None] = {}
        for c in r.findall(f"{_M}c"):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            v = c.find(f"{_M}v")
            if v is None:
                inline = c.find(f"{_M}is")
                val = _text(inline) if inline is not None else None
            elif c.get("t") == "s":
                val = strings[int(v.text)]
            else:
                val = v.text
            row[col] = val
        grid.append(row)
    if not grid:
        return []
    header = {k: (v or "").strip() for k, v in grid[0].items()}
    return [{header[k]: v for k, v in r.items() if header.get(k)} for r in grid[1:]]


def _clean(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


def to_record(raw: dict[str, str | None], sheet: str) -> dict[str, Any] | None:
    rec: dict[str, Any] = {c: None for c in COLS}
    for header, col in HEADER_MAP.items():
        rec[col] = _clean(raw.get(header))
    if not rec["census_gov_id"]:
        # 36 special districts (mostly new in 2022) carry only the 6-digit Census id.
        if not rec["census_pid6"]:
            return None
        rec["census_gov_id"] = f"pid6_{rec['census_pid6']}"
    active = (rec["is_active"] or "").upper()
    rec["is_active"] = True if active == "Y" else False if active == "N" else None
    rec["sheet"] = sheet
    rec["source_year"] = SOURCE_YEAR
    return rec


def read_workbook(data: bytes) -> list[dict[str, Any]]:
    """Every unit in the workbook (zip of the xlsx, or the xlsx itself)."""
    with zipfile.ZipFile(io.BytesIO(data)) as outer:
        names = outer.namelist()
        if "xl/workbook.xml" in names:
            return _read_xlsx(outer)
        xlsx = next(n for n in names if n.lower().endswith(".xlsx"))
        with zipfile.ZipFile(io.BytesIO(outer.read(xlsx))) as z:
            return _read_xlsx(z)


def _read_xlsx(z: zipfile.ZipFile) -> list[dict[str, Any]]:
    strings = _shared_strings(z)
    out: list[dict[str, Any]] = []
    for name, path in sheet_paths(z).items():
        sheet = SHEETS.get(name.strip())
        if sheet is None:
            logger.warning("Skipping unknown sheet {!r}", name)
            continue
        recs = [r for r in (to_record(x, sheet) for x in sheet_rows(z, path, strings)) if r]
        logger.info("{}: {:,} units", name, len(recs))
        out.extend(recs)
    return out


def fetch_zip() -> bytes:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = CACHE_DIR / "govt_units_2022.zip"
    if cached.exists():
        return cached.read_bytes()
    logger.info("Downloading {}", URL)
    resp = httpx.get(URL, headers={"User-Agent": USER_AGENT}, timeout=300, follow_redirects=True)
    resp.raise_for_status()
    cached.write_bytes(resp.content)
    return resp.content


def _upsert():
    sets = ", ".join(f"{c}=EXCLUDED.{c}" for c in COLS if c != "census_gov_id")
    return text(
        f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(':' + c for c in COLS)}) "
        f"ON CONFLICT (census_gov_id) DO UPDATE SET {sets}, ingested_at = NOW()"
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load the Census 2022 Government Units list into bronze")
    p.add_argument("--file", type=Path, help="Use this zip or xlsx instead of downloading")
    p.add_argument("--batch", type=int, default=5000)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    data = a.file.read_bytes() if a.file else fetch_zip()
    recs = read_workbook(data)
    by_id = {r["census_gov_id"]: r for r in recs}
    if len(by_id) != len(recs):
        logger.warning("{:,} repeated government ids; keeping the last row of each", len(recs) - len(by_id))
    recs = list(by_id.values())
    logger.info("{:,} governments in the workbook", len(recs))
    if a.dry_run:
        return 0

    engine = get_engine()
    up = _upsert()
    with engine.begin() as cx:
        for stmt in DDL:
            cx.execute(text(stmt))
        for i in range(0, len(recs), a.batch):
            cx.execute(up, recs[i:i + a.batch])
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
        cx.execute(text(f"ANALYZE {TABLE}"))
    logger.success("Loaded {:,} governments into {}", len(recs), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
