"""Load CDC PLACES county estimates for the survey map layer into bronze (#3112).

    python -m ingestion.cdc.places
    python -m ingestion.cdc.places --dry-run
    python -m ingestion.cdc.places --file data/cache/surveys/cdc/places_county_2025/places_county_2025_access2_crude.csv

Source: CDC, "PLACES: Local Data for Better Health, County Data, 2025 release" (data.cdc.gov dataset
``swc5-untb``, public domain). Only the measures named in
``web_docs/docs/development/topic-map-survey-layer.md`` are fetched, filtered on the server by Socrata
(``measureid`` and ``datavaluetypeid``): today ``ACCESS2``, current lack of health insurance among adults
aged 18-64, crude prevalence, with its 95% confidence interval. The 40-measure file is never downloaded.

Fetching is polite: one request, identified as ``open-navigator``, saved once under
``data/cache/surveys/cdc/places_county_2025/`` with a ``source.json`` (URL, fetched_at, release). An existing
file is read, not fetched again. Bronze keeps every value as the source gave it (text); typing and the
jurisdiction match are done in dbt.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine

DATASET_ID = "swc5-untb"
RELEASE = "places-2025"
USER_AGENT = "open-navigator (civic data research; https://github.com/getcommunityone/open-navigator)"
CACHE_DIR = Path("data/cache/surveys/cdc/places_county_2025")
TABLE = "bronze.bronze_cdc_places_county"
DEFAULT_MEASURE = "ACCESS2"
DEFAULT_VALUE_TYPE = "CrdPrv"  # crude prevalence

# Source column -> bronze column (all text).
COLUMN_MAP = {
    "year": "data_year",
    "stateabbr": "state_abbr",
    "statedesc": "state_desc",
    "locationname": "location_name",
    "locationid": "location_id",
    "datasource": "data_source",
    "category": "category",
    "categoryid": "category_id",
    "measureid": "measure_id",
    "measure": "measure",
    "short_question_text": "short_question_text",
    "datavaluetypeid": "data_value_type_id",
    "data_value_type": "data_value_type",
    "data_value_unit": "data_value_unit",
    "data_value": "data_value",
    "data_value_footnote_symbol": "data_value_footnote_symbol",
    "data_value_footnote": "data_value_footnote",
    "low_confidence_limit": "low_confidence_limit",
    "high_confidence_limit": "high_confidence_limit",
    "totalpopulation": "total_population",
    "totalpop18plus": "total_pop_18plus",
}
COLS = ["release", *COLUMN_MAP.values(), "source_url", "fetched_at"]
PK = ["release", "location_id", "measure_id", "data_value_type_id"]

DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
        release TEXT NOT NULL,
        data_year TEXT,
        state_abbr TEXT,
        state_desc TEXT,
        location_name TEXT,
        location_id TEXT NOT NULL,
        data_source TEXT,
        category TEXT,
        category_id TEXT,
        measure_id TEXT NOT NULL,
        measure TEXT,
        short_question_text TEXT,
        data_value_type_id TEXT NOT NULL,
        data_value_type TEXT,
        data_value_unit TEXT,
        data_value TEXT,
        data_value_footnote_symbol TEXT,
        data_value_footnote TEXT,
        low_confidence_limit TEXT,
        high_confidence_limit TEXT,
        total_population TEXT,
        total_pop_18plus TEXT,
        source_url TEXT,
        fetched_at TIMESTAMP,
        ingested_at TIMESTAMP DEFAULT NOW(),
        PRIMARY KEY (release, location_id, measure_id, data_value_type_id)
    )""",
]


def source_url(measure: str = DEFAULT_MEASURE, value_type: str = DEFAULT_VALUE_TYPE) -> str:
    return (
        f"https://data.cdc.gov/resource/{DATASET_ID}.csv"
        f"?measureid={measure}&datavaluetypeid={value_type}&$limit=50000&$order=locationid"
    )


def cache_path(measure: str, value_type: str) -> Path:
    suffix = "crude" if value_type == "CrdPrv" else value_type.lower()
    return CACHE_DIR / f"places_county_2025_{measure.lower()}_{suffix}.csv"


def parse_csv(data: str, url: str, fetched_at: datetime) -> list[dict[str, Any]]:
    """Rows of the Socrata CSV as bronze records (text values; empty -> None)."""
    out: list[dict[str, Any]] = []
    for raw in csv.DictReader(io.StringIO(data)):
        rec: dict[str, Any] = {"release": RELEASE, "source_url": url, "fetched_at": fetched_at}
        for src, col in COLUMN_MAP.items():
            v = raw.get(src)
            rec[col] = v.strip() if v and v.strip() else None
        if not rec["location_id"] or not rec["measure_id"] or not rec["data_value_type_id"]:
            continue
        out.append(rec)
    return out


def fetch(measure: str, value_type: str) -> tuple[str, str, datetime]:
    """Return (csv text, url, fetched_at). Reads the cached file if it exists; else fetches once."""
    path = cache_path(measure, value_type)
    meta = CACHE_DIR / "source.json"
    url = source_url(measure, value_type)
    if path.exists():
        fetched_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
        if meta.exists():
            try:
                fetched_at = datetime.fromisoformat(json.loads(meta.read_text())["fetched_at"].replace("Z", "+00:00"))
            except (KeyError, ValueError):
                pass
        logger.info("Using cached {}", path)
        return path.read_text(encoding="utf-8"), url, fetched_at
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Fetching {}", url)
    resp = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True)
    resp.raise_for_status()
    fetched_at = datetime.now(timezone.utc)
    path.write_text(resp.text, encoding="utf-8")
    if not meta.exists():
        meta.write_text(
            json.dumps(
                {
                    "publisher": "Centers for Disease Control and Prevention (CDC)",
                    "dataset": "PLACES: Local Data for Better Health, County Data, 2025 release",
                    "dataset_id": DATASET_ID,
                    "files": {path.name: url},
                    "fetched_at": fetched_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "release": RELEASE,
                },
                indent=2,
            )
        )
    return resp.text, url, fetched_at


def _upsert():
    sets = ", ".join(f"{c}=EXCLUDED.{c}" for c in COLS if c not in PK)
    return text(
        f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(':' + c for c in COLS)}) "
        f"ON CONFLICT ({', '.join(PK)}) DO UPDATE SET {sets}, ingested_at = NOW()"
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Load CDC PLACES 2025 county estimates (named measures) into bronze")
    p.add_argument("--measure", default=DEFAULT_MEASURE, help="PLACES measure id (default ACCESS2)")
    p.add_argument("--value-type", default=DEFAULT_VALUE_TYPE, help="CrdPrv (crude) or AgeAdjPrv")
    p.add_argument("--file", type=Path, help="Read this CSV instead of fetching")
    p.add_argument("--batch", type=int, default=2000)
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)

    if a.file:
        data, url, fetched_at = a.file.read_text(encoding="utf-8"), source_url(a.measure, a.value_type), datetime.now(timezone.utc)
    else:
        data, url, fetched_at = fetch(a.measure, a.value_type)
    recs = parse_csv(data, url, fetched_at)
    logger.info("{:,} {} rows parsed", len(recs), a.measure)
    if a.dry_run or not recs:
        return 0

    engine = get_engine()
    up = _upsert()
    with engine.begin() as cx:
        for stmt in DDL:
            cx.execute(text(stmt))
        for i in range(0, len(recs), a.batch):
            cx.execute(up, recs[i:i + a.batch])
    logger.success("Loaded {:,} rows into {}", len(recs), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
