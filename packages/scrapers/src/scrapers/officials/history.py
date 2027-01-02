"""The dated record of who each council page listed (#6065).

``bronze.bronze_official_page_person`` holds the newest read of a page. This table holds every read: one row per place,
day, source and member, added and never changed, so a meeting of January can be labelled with January's council. Only a
complete roster is kept (the rule in :mod:`scrapers.officials.roster`: at least three members of the governing body).

``source_kind`` is ``website`` for the government's own page today, and ``archive.org`` for a dated copy of it
(:mod:`scrapers.officials.archive_history`). The terms are worked out in dbt (``council_member_term``).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from typing import Any

SIGHTING_TABLE = "bronze.bronze_official_roster_sighting"
WEBSITE = "website"
ARCHIVE = "archive.org"

CREATE_SIGHTING_SQL = f"""
CREATE TABLE IF NOT EXISTS {SIGHTING_TABLE} (
    jurisdiction_id text NOT NULL,
    seen_on         date NOT NULL,
    source_kind     text NOT NULL,
    full_name       text NOT NULL,
    title           text,
    source_url      text NOT NULL,
    fetched_at      timestamptz NOT NULL,
    CONSTRAINT bronze_official_roster_sighting_pkey PRIMARY KEY (jurisdiction_id, seen_on, source_kind, full_name)
)
"""

INSERT_SIGHTING_SQL = f"""
INSERT INTO {SIGHTING_TABLE} (jurisdiction_id, seen_on, source_kind, full_name, title, source_url, fetched_at)
VALUES (%(jurisdiction_id)s, %(seen_on)s, %(source_kind)s, %(full_name)s, %(title)s, %(source_url)s, %(fetched_at)s)
ON CONFLICT DO NOTHING
"""


def sightings(
    people: Iterable[dict[str, Any]], source_kind: str, *, seen_on: date | None = None, source_url: str | None = None
) -> list[dict[str, Any]]:
    """History rows for the roster members among ``people`` (rows of ``page_people``). Staff are never kept here."""
    from scrapers.officials.read_pages import ROSTER_EXTRACTOR

    out = []
    for p in people:
        if p["extractor"] != ROSTER_EXTRACTOR:
            continue
        at: datetime = p["fetched_at"]
        out.append({
            "jurisdiction_id": p["jurisdiction_id"], "seen_on": seen_on or at.date(), "source_kind": source_kind,
            "full_name": p["full_name"], "title": p["title"], "source_url": source_url or p["source_url"], "fetched_at": at,
        })
    return out


def insert_sightings(cur: Any, rows: Iterable[dict[str, Any]]) -> None:
    for row in rows:
        cur.execute(INSERT_SIGHTING_SQL, row)
