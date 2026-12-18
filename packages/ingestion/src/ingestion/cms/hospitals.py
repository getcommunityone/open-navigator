"""CMS Care Compare "Hospital General Information": every Medicare-certified hospital -> bronze (#2623).

One row per hospital, keyed by its CMS certification number (CCN, the file's "Facility ID"), with the name, address,
county, phone, hospital type, ownership and whether it has emergency services, as CMS publishes them. The file is
public domain (U.S. government work) on the Provider Data Catalog (data.cms.gov/provider-data), refreshed quarterly.

Two ways in, as ``ingestion.cms.timely_care``:

* ``--file <csv>``: a copy of the dataset's CSV already downloaded (``data/cache/cms/hospital_general_information/``).
* ``--download``: reads the dataset's catalog entry for its CSV link and release date, then fetches that CSV once,
  identified as ``open-navigator``. The catalog title must be "Hospital General Information", or nothing is fetched.

Bronze ``bronze.bronze_cms_hospital_general``: one row per CCN (PK ``facility_id``); a newer file replaces a row.
Every column stays text as published, except the parsed ``emergency_services`` flag.

Usage::

    python -m ingestion.cms.hospitals --file data/cache/cms/hospital_general_information/<file>.csv --dry-run
    python -m ingestion.cms.hospitals --download
"""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.cms.timely_care import (
    CATALOG_ITEM_URL,
    DATASET_PAGE_URL,
    LayoutError,
    read_csv_text,
)

#: "Hospital General Information" in the Provider Data Catalog (checked 2026-12-18: public, modified 2026-10-26).
DATASET_ID = "xubh-q36u"
EXPECTED_TITLE = "hospital general information"
TABLE = "bronze.bronze_cms_hospital_general"

HEADERS: dict[str, tuple[str, ...]] = {
    "facility_id": ("facility id", "facility_id", "provider id", "ccn"),
    "facility_name": ("facility name", "facility_name", "hospital name"),
    "address": ("address",),
    "city": ("city/town", "citytown", "city"),
    "state_code": ("state",),
    "zip_code": ("zip code", "zip_code"),
    "county_parish": ("county/parish", "countyparish", "county name", "county"),
    "phone": ("telephone number", "telephone_number", "phone number"),
    "hospital_type": ("hospital type", "hospital_type"),
    "ownership": ("hospital ownership", "hospital_ownership"),
    "emergency_services_raw": ("emergency services", "emergency_services"),
    "birthing_friendly_raw": (
        "meets criteria for birthing friendly designation",
        "meets_criteria_for_birthing_friendly_designation",
    ),
    "overall_rating_raw": ("hospital overall rating", "hospital_overall_rating"),
}
REQUIRED = ("facility_id", "facility_name", "state_code")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    facility_id             text        PRIMARY KEY,
    facility_name           text        NOT NULL,
    address                 text,
    city                    text,
    state_code              varchar(2),
    zip_code                text,
    county_parish           text,
    phone                   text,
    hospital_type           text,
    ownership               text,
    emergency_services_raw  text,
    emergency_services      boolean,
    birthing_friendly_raw   text,
    overall_rating_raw      text,
    dataset_id              text        NOT NULL,
    release_date            text,
    source_url              text        NOT NULL,
    fetched_at              timestamptz NOT NULL,
    loaded_at               timestamptz NOT NULL DEFAULT now()
)
"""


@dataclass(frozen=True)
class HospitalRow:
    facility_id: str
    facility_name: str
    address: str | None
    city: str | None
    state_code: str | None
    zip_code: str | None
    county_parish: str | None
    phone: str | None
    hospital_type: str | None
    ownership: str | None
    emergency_services_raw: str | None
    emergency_services: bool | None
    birthing_friendly_raw: str | None
    overall_rating_raw: str | None
    dataset_id: str
    release_date: str | None
    source_url: str
    fetched_at: datetime


COLS = tuple(HospitalRow.__dataclass_fields__)
UPSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(f'%({c})s' for c in COLS)}) "
    "ON CONFLICT (facility_id) DO UPDATE SET "
    + ", ".join(f"{c} = excluded.{c}" for c in COLS if c != "facility_id")
    + ", loaded_at = now()"
)


def yes_no(value: str | None) -> bool | None:
    """CMS writes Yes/No (or Y/N); anything else, including blank, is unknown, never a guess."""
    s = (value or "").strip().lower()
    return (
        True
        if s in ("yes", "y", "true")
        else False
        if s in ("no", "n", "false")
        else None
    )


def _header_map(fieldnames: Iterable[str]) -> dict[str, str]:
    by_lower = {f.strip().lower(): f for f in fieldnames if f}
    out: dict[str, str] = {}
    for col, aliases in HEADERS.items():
        for a in aliases:
            if a in by_lower:
                out[col] = by_lower[a]
                break
    missing = [c for c in REQUIRED if c not in out]
    if missing:
        raise LayoutError(
            f"missing {', '.join(missing)}; the file has: {', '.join(by_lower)}"
        )
    return out


def parse(
    records: Iterable[dict[str, Any]],
    fieldnames: Iterable[str],
    *,
    dataset_id: str,
    release_date: str | None,
    source_url: str,
    fetched_at: datetime | None = None,
) -> list[HospitalRow]:
    """One typed row per CCN; a row with no CCN or name is left out, and a repeated CCN keeps its last row."""
    cols = _header_map(fieldnames)
    fetched_at = fetched_at or datetime.now(UTC)
    rows: dict[str, HospitalRow] = {}
    skipped = 0

    def get(rec: dict[str, Any], col: str) -> str | None:
        if col not in cols:
            return None
        v = rec.get(cols[col])
        v = "" if v is None else str(v).strip()
        return v or None

    for rec in records:
        ccn = get(rec, "facility_id")
        name = get(rec, "facility_name")
        if not ccn or not name:
            skipped += 1
            continue
        state = (get(rec, "state_code") or "").upper()
        emergency = get(rec, "emergency_services_raw")
        row = HospitalRow(
            facility_id=ccn.upper().zfill(
                6
            ),  # CCNs are 6 characters; a spreadsheet can drop leading zeros
            facility_name=name,
            address=get(rec, "address"),
            city=get(rec, "city"),
            state_code=state if len(state) == 2 else None,
            zip_code=get(rec, "zip_code"),
            county_parish=get(rec, "county_parish"),
            phone=get(rec, "phone"),
            hospital_type=get(rec, "hospital_type"),
            ownership=get(rec, "ownership"),
            emergency_services_raw=emergency,
            emergency_services=yes_no(emergency),
            birthing_friendly_raw=get(rec, "birthing_friendly_raw"),
            overall_rating_raw=get(rec, "overall_rating_raw"),
            dataset_id=dataset_id,
            release_date=release_date,
            source_url=source_url,
            fetched_at=fetched_at,
        )
        rows[row.facility_id] = row
    if skipped:
        logger.warning(
            "{:,} hospital rows had no CCN or name and were left out", skipped
        )
    return list(rows.values())


def download(dataset_id: str = DATASET_ID) -> tuple[str, str | None, str]:
    """The dataset CSV's text, its release date and its URL, from the catalog entry. One request each, honest UA."""
    import httpx
    from core_lib.http.user_agent import USER_AGENT

    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=120, follow_redirects=True
    ) as client:
        meta_resp = client.get(CATALOG_ITEM_URL.format(dataset_id=dataset_id))
        meta_resp.raise_for_status()
        meta = meta_resp.json()
        title = str(meta.get("title", ""))
        if EXPECTED_TITLE not in title.lower():
            raise LayoutError(
                f"dataset {dataset_id} is {title!r}, not Hospital General Information; check the id"
            )
        urls = [
            d.get("downloadURL")
            for d in meta.get("distribution", [])
            if d.get("downloadURL")
        ]
        if not urls:
            raise LayoutError(f"dataset {dataset_id} lists no download URL")
        csv_resp = client.get(urls[0])
        csv_resp.raise_for_status()
        return csv_resp.text, meta.get("modified"), urls[0]


def write(rows: Sequence[HospitalRow], url: str, chunk: int = 2000) -> int:
    import psycopg2
    from psycopg2.extras import execute_batch

    conn = psycopg2.connect(url)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            execute_batch(cur, UPSERT, [asdict(r) for r in rows], page_size=chunk)
    finally:
        conn.close()
    return len(rows)


def summarize(rows: Sequence[HospitalRow]) -> dict[str, int]:
    return {
        "rows": len(rows),
        "states": len({r.state_code for r in rows if r.state_code}),
        "emergency": sum(1 for r in rows if r.emergency_services),
    }


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Load CMS Hospital General Information into bronze (#2623)"
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--file", type=Path, help="a downloaded copy of the dataset CSV")
    src.add_argument(
        "--download",
        action="store_true",
        help="fetch the CSV named in the catalog entry",
    )
    p.add_argument("--dataset-id", default=DATASET_ID)
    p.add_argument(
        "--release-date", help="with --file: the release date shown in the catalog"
    )
    p.add_argument(
        "--dry-run", action="store_true", help="parse and report counts; write nothing"
    )
    p.add_argument("--database-url", default="", help="default: the dev target")
    a = p.parse_args(argv)
    if a.file:
        if not a.file.exists():
            logger.error("file not found: {}", a.file)
            return 2
        text, release, source_url = (
            a.file.read_text(encoding="utf-8-sig"),
            a.release_date,
            DATASET_PAGE_URL.format(dataset_id=a.dataset_id),
        )
    else:
        text, release, source_url = download(a.dataset_id)
    records, fieldnames = read_csv_text(text)
    rows = parse(
        records,
        fieldnames,
        dataset_id=a.dataset_id,
        release_date=release,
        source_url=source_url,
    )
    logger.info(
        "{rows:,} hospitals in {states} states and territories; {emergency:,} with emergency services",
        **summarize(rows),
    )
    if a.dry_run or not rows:
        return 0 if rows or a.dry_run else 1
    from core_lib.db.target_url import resolve_target_database_url

    n = write(rows, a.database_url or resolve_target_database_url("dev"))
    logger.success("upserted {:,} rows into {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
