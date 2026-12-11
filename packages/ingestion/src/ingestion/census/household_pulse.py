"""Load Census Household Pulse Survey state tables for the survey map layer into bronze (#3112).

    python -m ingestion.census.household_pulse
    python -m ingestion.census.household_pulse --dry-run
    python -m ingestion.census.household_pulse --dir data/cache/surveys/census/hps_phase42_cycle09

Source: U.S. Census Bureau, Household Pulse Survey, Phase 4.2 Cycle 09 (collected August 20 - September 16, 2024,
released October 3, 2024), "Detailed Tables" and "Standard Error Tables". It is the most recent cycle that
publishes state tables: the cross-sectional survey ended with Cycle 09, and the 2025-2026 HTOPS releases publish
national, region and metro tables only. Each table is a workbook with a "US" sheet, one sheet per state and DC
(sheet name = postal code), and 15 metro sheets (not loaded).

Two tables are loaded, only the "Total" row of each (all adults in the universe; the by-characteristic rows are
not used):
  * employ1  Employment Table 1, Experienced Loss of Employment Income (universe: adults 18 and older)
  * housing1b  Housing Table 1b, Last Month's Payment Status for Renter-Occupied Housing Units (universe: adults
    18 and older in renter-occupied housing units)
plus the Census "State Level Quality Measures" workbook (Table A1: sample size and number of respondents per
state), whose Cycle 9 respondents are the sample size shown with each estimate.

The workbooks are read with the standard library (zipfile + ElementTree). Fetching is polite: identified as
``open-navigator``, one request at a time a few seconds apart, each file once (an existing file is read, not
fetched again), with a ``source.json`` next to the files. Bronze keeps the cells as published (estimates are
counts of adults; "-" stays as text with a null number); typing, the percent and the jurisdiction match are done
in dbt.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine
from .government_units import _M, _shared_strings, sheet_paths
import xml.etree.ElementTree as ET

USER_AGENT = "open-navigator (civic data research; https://github.com/getcommunityone/open-navigator)"
CACHE_DIR = Path("data/cache/surveys/census/hps_phase42_cycle09")
TABLE = "bronze.bronze_census_pulse_state"
BASE = "https://www2.census.gov/programs-surveys/demo/tables/hhp/2024/cycle09"
QUALITY_URL = (
    "https://www2.census.gov/programs-surveys/demo/technical-documentation/hhp/"
    "Household-Pulse-Survey-State-Level-Quality-Measures_Cycle09.xlsx"
)
QUALITY_FILE = "state_quality_measures_cycle09.xlsx"
CYCLE = "hps-4.2-cycle-09"
PERIOD_START = "2024-08-20"
PERIOD_END = "2024-09-16"
FETCH_PAUSE_SECONDS = 4

# table_id -> workbook stem, and the columns kept: key -> (column index, expected sub-header text).
# The sub-header row (Yes / No / Did not report) is checked so a layout change fails loudly.
TABLES: dict[str, dict[str, Any]] = {
    "employ1": {
        "stem": "employ1",
        "columns": {"total": (1, None), "yes": (2, "Yes"), "no": (3, "No"), "did_not_report": (4, "Did not report")},
    },
    "housing1b": {
        "stem": "housing1b",
        "columns": {"total": (1, None), "yes": (2, "Yes"), "no": (3, "No"), "did_not_report": (4, "Did not report")},
    },
}
NON_STATE_SHEETS = {"US"}

COLS = [
    "cycle", "period_start", "period_end", "table_id", "table_title", "universe", "area_label",
    "column_key", "column_label", "estimate_raw", "estimate", "se_raw", "se", "source_url", "se_source_url", "fetched_at",
]
PK = ["cycle", "table_id", "area_label", "column_key"]

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        cycle TEXT NOT NULL,
        period_start DATE,
        period_end DATE,
        table_id TEXT NOT NULL,
        table_title TEXT,
        universe TEXT,
        area_label TEXT NOT NULL,
        column_key TEXT NOT NULL,
        column_label TEXT,
        estimate_raw TEXT,
        estimate NUMERIC,
        se_raw TEXT,
        se NUMERIC,
        source_url TEXT,
        se_source_url TEXT,
        fetched_at TIMESTAMP,
        ingested_at TIMESTAMP DEFAULT NOW(),
        PRIMARY KEY (cycle, table_id, area_label, column_key)
    )""",
]

_NUM = re.compile(r"^-?[\d,]*\.?\d+$")


def to_number(raw: str | None) -> float | None:
    """A published cell as a number; '-' (suppressed or zero) and blanks are None."""
    if raw is None:
        return None
    raw = raw.strip().replace(",", "")
    return float(raw) if _NUM.match(raw) else None


def read_grids(data: Any) -> dict[str, list[list[str | None]]]:
    """Every worksheet of an xlsx (path or file object) as a grid of rows (column index -> text)."""
    out: dict[str, list[list[str | None]]] = {}
    with zipfile.ZipFile(data) as z:
        strings = _shared_strings(z)
        for name, path in sheet_paths(z).items():
            grid = []
            for r in ET.fromstring(z.read(path)).find(f"{_M}sheetData"):
                cells: dict[int, str | None] = {}
                for c in r.findall(f"{_M}c"):
                    ref = re.match(r"[A-Z]+", c.get("r")).group(0)
                    idx = 0
                    for ch in ref:
                        idx = idx * 26 + ord(ch) - 64
                    v = c.find(f"{_M}v")
                    if v is None:
                        continue
                    cells[idx - 1] = strings[int(v.text)] if c.get("t") == "s" else v.text
                if cells:
                    grid.append([cells.get(i) for i in range(max(cells) + 1)])
            out[name] = grid
    return out


def _cell(row: list[str | None], i: int) -> str | None:
    return row[i] if i < len(row) else None


def parse_table(grid: list[list[str | None]], columns: dict[str, tuple[int, str | None]]) -> dict[str, Any]:
    """Title, universe, column labels and the 'Total' row cells of one state sheet."""
    title = (grid[0][0] or "").strip()
    universe = next((r[0].strip() for r in grid[1:8] if r and r[0] and r[0].startswith("Total Population")), None)
    header = next(r for r in grid if r and r[0] == "Select characteristics")
    sub = grid[grid.index(header) + 1]
    total = next(r for r in grid if r and (r[0] or "").strip() == "Total")
    cells: dict[str, dict[str, str | None]] = {}
    for key, (idx, expect) in columns.items():
        if expect is not None and (_cell(sub, idx) or "").strip() != expect:
            raise ValueError(f"column {idx} sub-header is {_cell(sub, idx)!r}, expected {expect!r}")
        label = (_cell(header, idx) or "").strip()
        sublabel = (_cell(sub, idx) or "").strip()
        cells[key] = {"label": f"{label}: {sublabel}" if sublabel else (label or "Total"), "value": _cell(total, idx)}
    return {"title": title, "universe": universe, "cells": cells}


def table_records(
    table_id: str, est_grids: dict, se_grids: dict, source_url: str, se_url: str, fetched_at: datetime
) -> list[dict[str, Any]]:
    cfg = TABLES[table_id]
    out: list[dict[str, Any]] = []
    for sheet, grid in est_grids.items():
        if sheet in NON_STATE_SHEETS or len(sheet) != 2:
            continue
        est = parse_table(grid, cfg["columns"])
        se = parse_table(se_grids[sheet], cfg["columns"])
        for key, c in est["cells"].items():
            sv = se["cells"][key]["value"]
            out.append({
                "cycle": CYCLE, "period_start": PERIOD_START, "period_end": PERIOD_END,
                "table_id": table_id, "table_title": est["title"].rsplit(":", 1)[0].strip(),
                "universe": est["universe"], "area_label": sheet, "column_key": key, "column_label": c["label"],
                "estimate_raw": c["value"], "estimate": to_number(c["value"]),
                "se_raw": sv, "se": to_number(sv),
                "source_url": source_url, "se_source_url": se_url, "fetched_at": fetched_at,
            })
    return out


def quality_records(grids: dict, url: str, fetched_at: datetime) -> list[dict[str, Any]]:
    """Table A1: per-state Cycle 9 Sample Size and Number of Respondents (area_label = state name)."""
    out: list[dict[str, Any]] = []
    wanted = {"Sample Size": "sample_size", "Number of Respondents": "number_of_respondents"}
    for row in grids["Appendix A1"]:
        if len(row) >= 5 and row[2] in wanted and row[1]:
            out.append({
                "cycle": CYCLE, "period_start": PERIOD_START, "period_end": PERIOD_END,
                "table_id": "quality_a1", "table_title": "Table A1. State Level Sample Counts, Number of Respondents",
                "universe": None, "area_label": row[1].strip(), "column_key": wanted[row[2]],
                "column_label": f"{row[2]} (Cycle 9)", "estimate_raw": row[4], "estimate": to_number(row[4]),
                "se_raw": None, "se": None, "source_url": url, "se_source_url": None, "fetched_at": fetched_at,
            })
    return out


def _get(url: str, path: Path) -> datetime:
    """Fetch url once into path (skipped when the file exists). Returns the fetch time."""
    if path.exists():
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    logger.info("Fetching {}", url)
    resp = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True)
    resp.raise_for_status()
    path.write_bytes(resp.content)
    time.sleep(FETCH_PAUSE_SECONDS)
    return datetime.now(timezone.utc)


def _urls(table_id: str) -> tuple[str, str, str, str]:
    stem = TABLES[table_id]["stem"]
    return (f"{stem}_cycle09.xlsx", f"{BASE}/{stem}_cycle09.xlsx", f"{stem}_se_cycle09.xlsx", f"{BASE}/{stem}_se_cycle09.xlsx")


def load_records(cache: Path, fetch_missing: bool = True) -> list[dict[str, Any]]:
    cache.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    out: list[dict[str, Any]] = []
    for table_id in TABLES:
        f, url, f_se, url_se = _urls(table_id)
        t = _get(url, cache / f) if fetch_missing else datetime.fromtimestamp((cache / f).stat().st_mtime, tz=timezone.utc)
        if fetch_missing:
            _get(url_se, cache / f_se)
        files[f], files[f_se] = url, url_se
        out += table_records(table_id, read_grids(cache / f), read_grids(cache / f_se), url, url_se, t)
    t = _get(QUALITY_URL, cache / QUALITY_FILE) if fetch_missing else datetime.fromtimestamp((cache / QUALITY_FILE).stat().st_mtime, tz=timezone.utc)
    files[QUALITY_FILE] = QUALITY_URL
    out += quality_records(read_grids(cache / QUALITY_FILE), QUALITY_URL, t)
    meta = cache / "source.json"
    if not meta.exists():
        meta.write_text(json.dumps({
            "publisher": "U.S. Census Bureau", "survey": "Household Pulse Survey, Phase 4.2 Cycle 09",
            "period": [PERIOD_START, PERIOD_END], "released": "2024-10-03", "files": files,
            "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }, indent=2))
    return out


def _upsert():
    sets = ", ".join(f"{c}=EXCLUDED.{c}" for c in COLS if c not in PK)
    return text(
        f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(':' + c for c in COLS)}) "
        f"ON CONFLICT ({', '.join(PK)}) DO UPDATE SET {sets}, ingested_at = NOW()"
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load Census Household Pulse (Phase 4.2 Cycle 09) state tables into bronze")
    p.add_argument("--dir", type=Path, default=CACHE_DIR, help="Cache directory holding the workbooks")
    p.add_argument("--no-fetch", action="store_true", help="Read the cache only; never fetch")
    p.add_argument("--batch", type=int, default=2000)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    recs = load_records(a.dir, fetch_missing=not a.no_fetch)
    logger.info("{:,} cells parsed", len(recs))
    if a.dry_run or not recs:
        return 0
    engine = get_engine()
    up = _upsert()
    with engine.begin() as cx:
        for stmt in DDL:
            cx.execute(text(stmt))
        for i in range(0, len(recs), a.batch):
            cx.execute(up, recs[i:i + a.batch])
    logger.success("Loaded {:,} cells into {}", len(recs), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
