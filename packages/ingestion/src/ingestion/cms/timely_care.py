"""CMS Care Compare "Timely and Effective Care - Hospital": ER visit times (OP-18b, OP-18c) -> bronze (#3136).

OP-18b is the median time patients spent in the emergency department before going home, per hospital, over a past
12-month period; OP-18c is the same for psychiatric/mental health patients. CMS refreshes the file quarterly on the
Provider Data Catalog (data.cms.gov/provider-data). It is not live: every figure carries its period, and the site never
calls it current (web_docs/docs/development/health-wait-times-sources.md).

Two ways in:

* ``--file <csv>``: a copy of the dataset's CSV already downloaded (``data/cache/cms/``). No network.
* ``--download``: reads the dataset's catalog entry (``/api/1/metastore/schemas/dataset/items/<id>``) for its CSV link
  and release date, then fetches that CSV once, identified as ``open-navigator``. The dataset id must be confirmed in
  the catalog before the first run (see the docs page); ``DATASET_ID`` holds the expected one.

Only OP-18b and OP-18c rows are kept. A hospital whose score isn't a number ("Not Available") keeps its row with
``minutes`` null, so bronze matches the source; the mart drops it and the site says nothing for that hospital, never 0.

Bronze ``bronze.bronze_cms_timely_care``: one row per hospital (CMS certification number) x measure x period end.
PK (``facility_id``, ``measure_id``, ``end_date``).

Usage::

    python -m ingestion.cms.timely_care --file data/cache/cms/timely_effective_care_hospital.csv --dry-run
    python -m ingestion.cms.timely_care --download
"""

from __future__ import annotations

import argparse
import csv
import io
import re
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

#: "Timely and Effective Care - Hospital" in the Provider Data Catalog. Confirm in the catalog before the first
#: download (the docs page records the check).
DATASET_ID = "yv7e-xc69"
CATALOG_ITEM_URL = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{dataset_id}"
DATASET_PAGE_URL = "https://data.cms.gov/provider-data/dataset/{dataset_id}"
MEASURES = ("OP_18b", "OP_18c")
TABLE = "bronze.bronze_cms_timely_care"

#: Source header -> our column. The CSV uses title-case headers; the catalog API uses snake case. Both are accepted.
HEADERS: dict[str, tuple[str, ...]] = {
    "facility_id": ("facility id", "facility_id", "provider id", "ccn"),
    "facility_name": ("facility name", "facility_name", "hospital name"),
    "address": ("address",),
    "city": ("city/town", "citytown", "city"),
    "state_code": ("state",),
    "zip_code": ("zip code", "zip_code"),
    "measure_id": ("measure id", "measure_id"),
    "measure_name": ("measure name", "measure_name"),
    "score_raw": ("score",),
    "sample": ("sample",),
    "footnote": ("footnote",),
    "start_date": ("start date", "start_date"),
    "end_date": ("end date", "end_date"),
}
REQUIRED = ("facility_id", "measure_id", "score_raw", "end_date")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    facility_id    text        NOT NULL,
    facility_name  text,
    address        text,
    city           text,
    state_code     varchar(2),
    zip_code       text,
    measure_id     text        NOT NULL,
    measure_name   text,
    score_raw      text,
    minutes        integer,
    sample         integer,
    footnote       text,
    start_date     date,
    end_date       date        NOT NULL,
    dataset_id     text        NOT NULL,
    release_date   text,
    source_url     text        NOT NULL,
    fetched_at     timestamptz NOT NULL,
    loaded_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (facility_id, measure_id, end_date)
)
"""


class LayoutError(ValueError):
    """The file lacks a column this loader needs."""


@dataclass(frozen=True)
class TimelyCareRow:
    facility_id: str
    facility_name: str | None
    address: str | None
    city: str | None
    state_code: str | None
    zip_code: str | None
    measure_id: str
    measure_name: str | None
    score_raw: str | None
    minutes: int | None
    sample: int | None
    footnote: str | None
    start_date: date | None
    end_date: date
    dataset_id: str
    release_date: str | None
    source_url: str
    fetched_at: datetime


COLS = tuple(TimelyCareRow.__dataclass_fields__)
KEY = ("facility_id", "measure_id", "end_date")
UPSERT = (
    f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES ({', '.join(f'%({c})s' for c in COLS)}) "
    f"ON CONFLICT ({', '.join(KEY)}) DO UPDATE SET "
    + ", ".join(f"{c} = excluded.{c}" for c in COLS if c not in KEY)
    + ", loaded_at = now()"
)


def parse_date(value: str | None) -> date | None:
    """CMS writes ``MM/DD/YYYY`` in the CSV and ISO in the API."""
    s = (value or "").strip()
    s = s.split("T", 1)[0]  # an ISO timestamp: keep the date
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).date()  # noqa: DTZ007 - a calendar date, no time zone
        except ValueError:
            continue
    return None


def parse_int(value: str | None) -> int | None:
    """A whole number of minutes or patients; "Not Available", blanks and ranges are None. Never 0 for a gap."""
    s = (value or "").strip().replace(",", "")
    if not re.fullmatch(r"\d+(?:\.0+)?", s):
        return None
    return int(float(s))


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
) -> list[TimelyCareRow]:
    """The OP-18b/OP-18c rows, typed. Rows of other measures, or with no hospital id or period end, are left out."""
    cols = _header_map(fieldnames)
    fetched_at = fetched_at or datetime.now(UTC)
    rows: dict[tuple[str, str, date], TimelyCareRow] = {}
    skipped = 0
    duplicates = 0

    def get(rec: dict[str, Any], col: str) -> str | None:
        if col not in cols:
            return None
        v = rec.get(cols[col])
        v = "" if v is None else str(v).strip()
        return v or None

    for rec in records:
        measure = get(rec, "measure_id")
        if measure not in MEASURES:
            continue
        facility = get(rec, "facility_id")
        end = parse_date(get(rec, "end_date"))
        if not facility or end is None:
            skipped += 1
            continue
        state = (get(rec, "state_code") or "").upper() or None
        score = get(rec, "score_raw")
        row = TimelyCareRow(
            facility_id=facility.zfill(
                6
            ),  # CCNs are 6 characters; a spreadsheet can drop leading zeros
            facility_name=get(rec, "facility_name"),
            address=get(rec, "address"),
            city=get(rec, "city"),
            state_code=state if state and len(state) == 2 else None,
            zip_code=get(rec, "zip_code"),
            measure_id=measure,
            measure_name=get(rec, "measure_name"),
            score_raw=score,
            minutes=parse_int(score),
            sample=parse_int(get(rec, "sample")),
            footnote=get(rec, "footnote"),
            start_date=parse_date(get(rec, "start_date")),
            end_date=end,
            dataset_id=dataset_id,
            release_date=release_date,
            source_url=source_url,
            fetched_at=fetched_at,
        )
        key = (row.facility_id, row.measure_id, row.end_date)
        if key in rows:
            duplicates += 1
        rows[key] = row
    if skipped:
        logger.warning(
            "{:,} ER-time rows had no hospital id or period end and were left out",
            skipped,
        )
    return list(rows.values())


def read_csv_text(text: str) -> tuple[list[dict[str, str]], list[str]]:
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    return list(reader), list(reader.fieldnames or [])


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
        title = meta.get("title", "")
        if "timely" not in title.lower():
            raise LayoutError(
                f"dataset {dataset_id} is {title!r}, not Timely and Effective Care; check the id"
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


def write(rows: Sequence[TimelyCareRow], url: str, chunk: int = 2000) -> int:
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


def summarize(rows: Sequence[TimelyCareRow]) -> dict[str, int]:
    return {
        "rows": len(rows),
        "hospitals": len({r.facility_id for r in rows}),
        "with_minutes": sum(1 for r in rows if r.minutes is not None),
        "op_18b": sum(1 for r in rows if r.measure_id == "OP_18b"),
    }


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Load CMS hospital ER visit times (OP-18b, OP-18c) into bronze (#3136)"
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
        "{rows:,} ER-time rows for {hospitals:,} hospitals ({op_18b:,} OP-18b); {with_minutes:,} with a figure",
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
