"""Land the American Job Center list in bronze (#2709).

Source: the U.S. Department of Labor's "Comprehensive and Affiliate American Job Centers" file from CareerOneStop
(https://www.careeronestop.org/Developers/Data/comprehensive-and-affiliate-american-job-centers.aspx).
The site serves a bot check (Cloudflare), so this loader never downloads. The owner downloads
``XLS_AJC_Data_ACC.xlsx`` in a browser and saves it to ``data/cache/careeronestop/``; this reads that local file.

Every column lands in bronze (names and rep contacts included; bronze keeps the source whole, privacy is applied where
data is served). The file's own latitude and longitude come from geocodio under its license: they stay in bronze and are
never served (the mart uses our own Census / Nominatim points).

One row per center in ``bronze.bronze_job_resource_raw`` (``source_dataset`` + ``source_record_id`` primary key),
``record`` holds the row's columns as published. Job clubs have no downloadable file (DOL: on request), so they are not
loaded.

Run::

    python -m ingestion.careeronestop.job_resources --dry-run
    python -m ingestion.careeronestop.job_resources --file data/cache/careeronestop/XLS_AJC_Data_ACC.xlsx
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from xml.etree import ElementTree as ET

import psycopg2
import psycopg2.extras
from core_lib.db import dsn_host, resolve_target_database_url
from loguru import logger

SOURCE_DATASET = "ajc"
DEFAULT_FILE = Path("data/cache/careeronestop/XLS_AJC_Data_ACC.xlsx")
TABLE = "bronze.bronze_job_resource_raw"
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    source_dataset   text NOT NULL,
    source_record_id text NOT NULL,
    record           jsonb NOT NULL,
    source_file_date date,
    ingested_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (source_dataset, source_record_id)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (source_dataset, source_record_id, record, source_file_date, ingested_at)
VALUES %s
ON CONFLICT (source_dataset, source_record_id) DO UPDATE SET
    record = EXCLUDED.record,
    source_file_date = EXCLUDED.source_file_date,
    ingested_at = EXCLUDED.ingested_at
"""


def _col_index(ref: str) -> int:
    n = 0
    for ch in (c for c in ref if c.isalpha()):
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx_rows(path: Path) -> list[dict[int, str]]:
    """Every row of the first sheet as {column index: text}, empty cells left out. Standard library only."""
    with zipfile.ZipFile(path) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = [
                "".join(t.text or "" for t in si.iter(_NS + "t"))
                for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(
                    _NS + "si"
                )
            ]
        sheet = next(
            n for n in sorted(z.namelist()) if n.startswith("xl/worksheets/sheet")
        )
        rows: list[dict[int, str]] = []
        for r in ET.fromstring(z.read(sheet)).iter(_NS + "row"):
            cells: dict[int, str] = {}
            for c in r:
                if c.get("t") == "inlineStr":
                    text = "".join(t.text or "" for t in c.iter(_NS + "t"))
                else:
                    v = c.find(_NS + "v")
                    if v is None or v.text is None:
                        continue
                    text = shared[int(v.text)] if c.get("t") == "s" else v.text
                text = text.strip()
                if text:
                    cells[_col_index(c.get("r"))] = text
            rows.append(cells)
        return rows


def file_date(path: Path) -> date:
    """The workbook's own modified date when it has one, else the file's date."""
    try:
        with zipfile.ZipFile(path) as z:
            core = z.read("docProps/core.xml").decode("utf-8", "ignore")
        m = re.search(r"<dcterms:modified[^>]*>(\d{4}-\d{2}-\d{2})", core)
        if m:
            return date.fromisoformat(m.group(1))
    except (KeyError, OSError, zipfile.BadZipFile):
        pass
    return datetime.fromtimestamp(path.stat().st_mtime, tz=UTC).date()


def parse_records(path: Path) -> list[tuple[str, dict[str, str]]]:
    """(source_record_id, record) per center: the record keys are the file's header text, as published."""
    rows = read_xlsx_rows(path)
    if not rows:
        return []
    header = {i: h for i, h in rows[0].items()}
    if "ID" not in header.values() or "Name of Center" not in header.values():
        raise ValueError(
            f"{path} is not the American Job Center file (no ID / Name of Center columns)"
        )
    out: list[tuple[str, dict[str, str]]] = []
    for cells in rows[1:]:
        rec = {header[i]: v for i, v in cells.items() if i in header}
        rid = rec.get("ID")
        if rid and rec.get("Name of Center"):
            out.append((rid, rec))
    return out


def run(path: Path, *, dry_run: bool) -> int:
    records = parse_records(path)
    fdate = file_date(path)
    logger.info(
        "{:,} American Job Centers in {} (file date {})", len(records), path.name, fdate
    )
    if dry_run:
        return len(records)
    dsn = resolve_target_database_url("dev")
    logger.info("Target database: {}", dsn_host(dsn))
    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            psycopg2.extras.execute_values(
                cur,
                UPSERT_SQL,
                [(SOURCE_DATASET, rid, json.dumps(rec), fdate) for rid, rec in records],
                template="(%s, %s, %s::jsonb, %s, now())",
            )
    finally:
        conn.close()
    logger.success("Landed {:,} centers in {}", len(records), TABLE)
    return len(records)


def main() -> None:
    p = argparse.ArgumentParser(
        description="Load the American Job Center file into bronze (#2709)"
    )
    p.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="the XLSX the owner downloaded in a browser",
    )
    p.add_argument(
        "--dry-run", action="store_true", help="parse and count; write nothing"
    )
    args = p.parse_args()
    run(args.file, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
