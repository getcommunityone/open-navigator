"""Load the agendas and minutes archive.org saved from governments' own sites into bronze (#5880).

    python -m ingestion.internet_archive.load_government_documents --folder DIR [--folder DIR ...] [--apply]

A folder is one result of ``ingestion.internet_archive.government_documents`` (#5717): its ``documents.csv`` holds
``jurisdiction_id, original_url, capture_time, mime_type``. Every address goes in whole, the ones that are no meeting's
file too: which address is an agenda, and of which day, is decided in dbt (``int_web_archive_meeting_document``).

One row per place and address. An address saved more than once keeps its newest capture, and loading a folder again
changes nothing. Without ``--apply`` it only counts. Nothing is asked of the web.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.internet_archive.government_documents import DOCUMENT_COLUMNS

TABLE = "bronze.bronze_web_archive_government_document"
PAGE = 1000

DDL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        jurisdiction_id text NOT NULL,
        original_url    text NOT NULL,
        archive_url     text NOT NULL,
        capture_time    timestamptz NOT NULL,
        mime_type       text,
        loaded_at       timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (jurisdiction_id, original_url)
    );
"""

# Only a newer capture changes a row we hold.
UPSERT = f"""
    INSERT INTO {TABLE} AS held (jurisdiction_id, original_url, archive_url, capture_time, mime_type)
    VALUES %s
    ON CONFLICT (jurisdiction_id, original_url) DO UPDATE SET
        archive_url  = EXCLUDED.archive_url,
        capture_time = EXCLUDED.capture_time,
        mime_type    = EXCLUDED.mime_type,
        loaded_at    = now()
    WHERE EXCLUDED.capture_time > held.capture_time
    RETURNING (xmax = 0) AS is_new
"""

_CAPTURE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


@dataclass(frozen=True)
class Document:
    jurisdiction_id: str
    original_url: str
    capture_time: str  # 2026-01-05T12:00:00Z
    mime_type: str | None

    @property
    def archive_url(self) -> str:
        """The archived copy's address: the capture's 14 digits, then the original address."""
        stamp = re.sub(r"[^0-9]", "", self.capture_time)
        return f"https://web.archive.org/web/{stamp}/{self.original_url}"

    def row(self) -> tuple[Any, ...]:
        return (
            self.jurisdiction_id,
            self.original_url,
            self.archive_url,
            self.capture_time,
            self.mime_type,
        )


def _document(row: dict[str, str | None]) -> Document | None:
    """One line of ``documents.csv``, or None when it has no place, no web address or no real time."""
    place, url, taken = ((row.get(k) or "").strip() for k in DOCUMENT_COLUMNS[:3])
    if not place or not re.match(r"https?://\S", url, re.IGNORECASE) or "\x00" in url:
        return None
    if not _CAPTURE_TIME.fullmatch(taken):
        return None
    try:
        datetime.fromisoformat(taken)
    except ValueError:
        return None
    return Document(place, url, taken, (row.get("mime_type") or "").strip() or None)


def read_folders(folders: Iterable[Path]) -> tuple[list[Document], int]:
    """The folders' addresses, each once per place with its newest capture, and how many lines can't be used."""
    newest: dict[tuple[str, str], Document] = {}
    unusable = 0
    for folder in folders:
        path, lines = folder / "documents.csv", 0
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if set(DOCUMENT_COLUMNS) - set(reader.fieldnames or ()):
                raise ValueError(
                    f"{path} doesn't have the columns {', '.join(DOCUMENT_COLUMNS)}"
                )
            for row in reader:
                lines += 1
                doc = _document(row)
                if doc is None:
                    unusable += 1
                    continue
                key = (doc.jurisdiction_id, doc.original_url)
                if key not in newest or doc.capture_time > newest[key].capture_time:
                    newest[key] = doc
        logger.info("{}: {:,} addresses", folder, lines)
    return list(newest.values()), unusable


def load(conn: Any, documents: Sequence[Document]) -> tuple[int, int]:
    """Add the addresses we don't hold and any newer captures; returns (added, updated)."""
    from psycopg2.extras import execute_values

    with conn.cursor() as cur:
        cur.execute(DDL)
        done = execute_values(
            cur, UPSERT, [d.row() for d in documents], page_size=PAGE, fetch=True
        )
    conn.commit()
    added = sum(1 for (is_new,) in done if is_new)
    return added, len(done) - added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.internet_archive.load_government_documents",
        description=__doc__.split("\n")[0],
    )
    parser.add_argument(
        "--folder",
        type=Path,
        action="append",
        required=True,
        help="a results folder with documents.csv; may be repeated",
    )
    parser.add_argument(
        "--apply", action="store_true", help=f"write to {TABLE} (without it, only count)"
    )
    args = parser.parse_args(argv)
    missing = [f for f in args.folder if not (f / "documents.csv").is_file()]
    if missing:
        logger.error("no documents.csv in {}", ", ".join(map(str, missing)))
        return 2
    documents, unusable = read_folders(args.folder)
    if unusable:
        logger.warning(
            "{:,} lines have no place, web address or capture time and are left out", unusable
        )
    places = {d.jurisdiction_id for d in documents}
    logger.info("{:,} addresses of {:,} places", len(documents), len(places))
    if not args.apply:
        logger.info("Nothing written: add --apply to load them into {}", TABLE)
        return 0
    from ingestion.news.store import connect

    conn = connect()
    try:
        added, updated = load(conn, documents)
    finally:
        conn.close()
    logger.success("{:,} addresses added and {:,} updated in {}", added, updated, TABLE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
