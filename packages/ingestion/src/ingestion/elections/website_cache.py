"""Replay cached website-election scrapes into ``bronze.bronze_elections_scraped`` (#1635).

The legacy scraper ``scripts/datasources/jurisdiction_pilot/website_elections.py`` wrote one
JSON file per scrape under::

    data/cache/scraped_meetings/<ST>/<type>/<jid>/_downloads/website_elections/
        <jid>_elections_website_<UTC ts>.json

with ``elections``, ``candidacies`` and ``ballot_measures`` lists. This module rebuilds the
bronze rows from those files **without any network access**, using the newest file per
jurisdiction and the same row shaping and ``make_ocd_id`` keys as the legacy
``ingest_jurisdiction_elections_from_website``. It does not write the ``public.civic_*``
tables the legacy code also touched; dbt builds the election marts from bronze.

Re-runs are idempotent: a row is skipped when ``(record_type, ocd_id, source_name)`` already
exists.

Usage::

    python -m ingestion.elections.website_cache --dry-run
    python -m ingestion.elections.website_cache --states AL,GA
    python -m ingestion.elections.website_cache
"""

from __future__ import annotations

import argparse
import json
import os
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.openstates.sync_elections_to_c1 import make_ocd_id

WEBSITE_SOURCE_NAME = "bronze_election_website_scrape"
DEFAULT_CACHE_ROOT = Path("data/cache/scraped_meetings")
_FILE_GLOB = "*/*/*/_downloads/website_elections/*_elections_website_*.json"

COLUMNS: tuple[str, ...] = (
    "scrape_batch_id",
    "record_type",
    "ocd_id",
    "election_name",
    "election_date",
    "election_type",
    "election_status",
    "ocd_jurisdiction_id",
    "state_code",
    "jurisdiction_id",
    "candidate_name",
    "candidate_party",
    "candidate_post",
    "candidate_status",
    "measure_title",
    "measure_summary",
    "measure_classification",
    "measure_outcome",
    "source_url",
    "source_name",
    "raw_row",
    "scraped_at",
)


def _stable_key(*parts: str | None) -> str:
    return "|".join((p or "").strip().lower() for p in parts)


def _json_safe(value: Any) -> Any:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    return value


def _date_or_none(value: Any) -> str | None:
    """Keep an ISO date string the DB can cast; drop anything else (never invent a date)."""
    if value in (None, ""):
        return None
    text = str(value).strip()[:10]
    try:
        date.fromisoformat(text)
    except ValueError:
        return None
    return text


@dataclass
class CacheFile:
    path: Path
    jurisdiction_id: str
    timestamp: str


def newest_file_per_jurisdiction(paths: Iterable[Path]) -> list[CacheFile]:
    """Pick the newest ``*_elections_website_<ts>.json`` per jurisdiction id."""
    best: dict[str, CacheFile] = {}
    for p in paths:
        stem = p.stem
        if "_elections_website_" not in stem:
            continue
        jid, ts = stem.rsplit("_elections_website_", 1)
        cur = best.get(jid)
        if cur is None or ts > cur.timestamp:
            best[jid] = CacheFile(path=p, jurisdiction_id=jid, timestamp=ts)
    return [best[k] for k in sorted(best)]


def _row(**fields: Any) -> dict[str, Any]:
    row = {c: None for c in COLUMNS}
    row.update(fields)
    row["source_name"] = WEBSITE_SOURCE_NAME
    row["raw_row"] = _json_safe(row.get("raw_row") or {})
    return row


def rows_from_payload(payload: dict[str, Any], *, batch_id: str, fallback_jid: str) -> list[dict[str, Any]]:
    """Shape bronze rows from one cached payload, mirroring the legacy writer exactly."""
    jurisdiction_id = payload.get("jurisdiction_id") or fallback_jid
    state_code = (payload.get("state_code") or "").strip().upper()[:2] or None
    name = payload.get("jurisdiction_name") or jurisdiction_id
    scraped_at = payload.get("scraped_at")
    division_id = jurisdiction_id  # the cache does not store an OCD division id
    common = {
        "scrape_batch_id": batch_id,
        "ocd_jurisdiction_id": division_id,
        "state_code": state_code,
        "jurisdiction_id": jurisdiction_id,
        "scraped_at": scraped_at,
    }
    rows: list[dict[str, Any]] = []
    election_ids: list[str] = []

    for election in payload.get("elections") or []:
        ename = election.get("name") or "Election"
        eday = election.get("election_date")
        election_id = make_ocd_id("election", _stable_key(ename, str(eday or ""), jurisdiction_id))
        election_ids.append(election_id)
        rows.append(
            _row(
                **common,
                record_type="election",
                ocd_id=election_id,
                election_name=ename,
                election_date=_date_or_none(eday),
                election_type=election.get("election_type") or "unknown",
                election_status="scraped",
                source_url=election.get("source_url"),
                raw_row={**election, "jurisdiction_id": jurisdiction_id},
            )
        )

    default_election_id = election_ids[0] if election_ids else None
    if not default_election_id and payload.get("candidacies"):
        default_election_id = make_ocd_id(
            "election", _stable_key(jurisdiction_id, "website_election_placeholder")
        )
        rows.append(
            _row(
                **common,
                record_type="election",
                ocd_id=default_election_id,
                election_name=f"{name} elections (website scrape)",
                election_type="unknown",
                election_status="scraped",
                source_url=None,
                raw_row={"placeholder": True, "jurisdiction_id": jurisdiction_id},
            )
        )

    for candidacy in payload.get("candidacies") or []:
        office = candidacy.get("office") or "Office"
        person = candidacy.get("person_name") or "Unknown"
        parent_id = default_election_id or make_ocd_id(
            "election", _stable_key(jurisdiction_id, "orphan")
        )
        rows.append(
            _row(
                **common,
                record_type="candidacy",
                ocd_id=make_ocd_id(
                    "candidacy",
                    _stable_key(parent_id, office, person, candidacy.get("source_url")),
                ),
                candidate_name=person,
                candidate_party=candidacy.get("party"),
                candidate_post=office,
                candidate_status=candidacy.get("status") or "candidate",
                source_url=candidacy.get("source_url"),
                raw_row={**candidacy, "election_id": parent_id, "jurisdiction_id": jurisdiction_id},
            )
        )

    for measure in payload.get("ballot_measures") or []:
        title = measure.get("title") or "Ballot measure"
        rows.append(
            _row(
                **common,
                record_type="ballot_measure",
                ocd_id=make_ocd_id(
                    "ballotmeasure", _stable_key(default_election_id or jurisdiction_id, title)
                ),
                measure_title=title,
                measure_summary=measure.get("summary"),
                measure_classification=measure.get("classification"),
                source_url=measure.get("source_url"),
                raw_row={**measure, "jurisdiction_id": jurisdiction_id},
            )
        )
    return rows


@dataclass
class ReplayCounts:
    files: int = 0
    unreadable: int = 0
    by_type: dict[str, int] = field(default_factory=dict)


def iter_rows(cache_root: Path, states: set[str] | None, batch_id: str, counts: ReplayCounts) -> Iterator[dict[str, Any]]:
    files = newest_file_per_jurisdiction(cache_root.glob(_FILE_GLOB))
    for cf in files:
        state_dir = cf.path.relative_to(cache_root).parts[0].upper()
        if states and state_dir not in states:
            continue
        counts.files += 1
        try:
            payload = json.loads(cf.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            counts.unreadable += 1
            logger.warning("Skipping unreadable {}: {}", cf.path, exc)
            continue
        for row in rows_from_payload(payload, batch_id=batch_id, fallback_jid=cf.jurisdiction_id):
            counts.by_type[row["record_type"]] = counts.by_type.get(row["record_type"], 0) + 1
            yield row


_INSERT_SQL = f"""
    INSERT INTO bronze.bronze_elections_scraped ({", ".join(COLUMNS)})
    SELECT {", ".join(f"%({c})s" + ("::jsonb" if c == "raw_row" else "") for c in COLUMNS)}
    WHERE NOT EXISTS (
        SELECT 1 FROM bronze.bronze_elections_scraped e
        WHERE e.record_type = %(record_type)s AND e.ocd_id = %(ocd_id)s
          AND e.source_name = %(source_name)s
    )
"""


def _database_url() -> str:
    for var in ("OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV"):
        val = (os.getenv(var) or "").strip()
        if val:
            return val.replace("postgres://", "postgresql://", 1)
    raise SystemExit("Set OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV (dev/local only).")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cache-root", type=Path, default=DEFAULT_CACHE_ROOT)
    p.add_argument("--states", default="", help="Comma-separated state codes (default: all)")
    p.add_argument("--dry-run", action="store_true", help="Count rows; write nothing")
    args = p.parse_args(argv)

    states = {s.strip().upper() for s in args.states.split(",") if s.strip()} or None
    batch_id = str(uuid.uuid4())
    counts = ReplayCounts()
    rows = iter_rows(args.cache_root, states, batch_id, counts)

    if args.dry_run:
        n = sum(1 for _ in rows)
        logger.info("[dry-run] {} files, {} rows {}", counts.files, n, counts.by_type)
        return 0

    import psycopg2
    from psycopg2.extras import Json

    inserted = 0
    with psycopg2.connect(_database_url()) as conn, conn.cursor() as cur:
        for row in rows:
            row = {**row, "raw_row": Json(row["raw_row"])}
            cur.execute(_INSERT_SQL, row)
            inserted += cur.rowcount
    logger.success(
        "Replayed {} files (unreadable {}): {} rows built {}, {} inserted (batch {})",
        counts.files, counts.unreadable, sum(counts.by_type.values()), counts.by_type, inserted, batch_id,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
