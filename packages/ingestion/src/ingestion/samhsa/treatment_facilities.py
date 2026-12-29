"""Land SAMHSA FindTreatment.gov treatment facilities in bronze (#2354, #2549).

    python -m ingestion.samhsa.treatment_facilities                 # download + load
    python -m ingestion.samhsa.treatment_facilities --no-download   # load the cached file
    python -m ingestion.samhsa.treatment_facilities --dry-run       # parse and check, write nothing

Source: SAMHSA's FindTreatment.gov (https://findtreatment.gov/), the federal locator of
state-licensed mental health and substance use treatment facilities. The loader reads the
same ``/locator/exportsAsJson/v2`` JSON export the site's own search results use. Its
robots.txt allows all crawlers (``User-agent: *`` / ``Disallow:``); we identify as
``open-navigator``, request 500 facilities a page (57 pages) and wait between pages.
The listing is facilities and organizations only (practice addresses, no individuals).

Rows land raw as JSONB keyed by ``facility_key`` (the export has no facility id, so the key is
a SHA-256 of name, street, city, state, ZIP, phone and listing type: the export lists a
facility once per type, MH, SA or OTP). dbt does all typing and the mental
health vs addiction split from the ``Type of Care`` service field
(``stg_samhsa__treatment_facility``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

EXPORT_URL = "https://findtreatment.gov/locator/exportsAsJson/v2"
PAGE_SIZE = 500
PAGE_DELAY_S = 2.0
CACHE_DIR = Path("data/cache/samhsa")
CACHE_FILE = "findtreatment_facilities.json"
TABLE = "bronze.bronze_samhsa_treatment_facility"
REQUIRED_KEYS = ("name1", "city", "state", "zip", "services")


class FeedError(ValueError):
    """The payload isn't the JSON this loader expects."""


def facility_key(row: dict) -> str:
    parts = [
        str(row.get(k) or "").strip().lower()
        for k in (
            "name1",
            "name2",
            "street1",
            "city",
            "state",
            "zip",
            "phone",
            "typeFacility",
        )
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]


def validate_rows(rows: list[dict]) -> list[dict]:
    if not rows:
        raise FeedError("no facility rows")
    missing = [k for k in REQUIRED_KEYS if k not in rows[0]]
    if missing:
        raise FeedError(
            f"keys missing: {missing}; SAMHSA may have changed the export. "
            "Update ingestion.samhsa.treatment_facilities and stg_samhsa__treatment_facility."
        )
    return rows


def bronze_rows(
    rows: list[dict], *, file_sha256: str, seen_at: datetime
) -> list[tuple]:
    """One tuple per distinct facility_key; identical keys collapse to the last row."""
    out: dict[str, tuple] = {}
    for r in rows:
        rec = {k: v for k, v in r.items() if k != "_irow"}
        key = facility_key(rec)
        out[key] = (
            key,
            EXPORT_URL,
            file_sha256,
            json.dumps(rec, ensure_ascii=False),
            seen_at,
            seen_at,
        )
    return list(out.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        facility_key   text        PRIMARY KEY,
        source_url     text        NOT NULL,
        file_sha256    text        NOT NULL,
        record         jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (facility_key, source_url, file_sha256, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (facility_key) DO UPDATE SET
        source_url = EXCLUDED.source_url, file_sha256 = EXCLUDED.file_sha256,
        record = EXCLUDED.record, last_seen_at = EXCLUDED.last_seen_at
"""


def download(cache_dir: Path, delay_s: float = PAGE_DELAY_S) -> Path:
    import httpx

    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / CACHE_FILE
    rows: list[dict] = []
    with httpx.Client(
        timeout=120.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
    ) as client:
        page, total_pages = 1, 1
        while page <= total_pages:
            resp = client.get(EXPORT_URL, params={"pageSize": PAGE_SIZE, "page": page})
            if resp.status_code in (403, 429):
                raise FeedError(
                    f"HTTP {resp.status_code} from FindTreatment.gov; stopping (not retrying harder)"
                )
            resp.raise_for_status()
            body = resp.json()
            total_pages = int(body.get("totalPages") or 0)
            rows.extend(body.get("rows") or [])
            logger.info("page {}/{}: {:,} rows so far", page, total_pages, len(rows))
            page += 1
            if page <= total_pages:
                time.sleep(delay_s)
    target.write_text(
        json.dumps({"fetched_at": datetime.now(UTC).isoformat(), "rows": rows}),
        encoding="utf-8",
    )
    return target


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parents[5] / ".env")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--min-ratio", type=float, default=0.5)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dsn", default="")
    args = parser.parse_args(argv)

    path = args.cache_dir / CACHE_FILE if args.no_download else download(args.cache_dir)
    if not path.exists():
        logger.error("{} not found (run without --no-download)", path)
        return 2
    data = path.read_bytes()
    try:
        parsed = validate_rows(json.loads(data)["rows"])
    except FeedError as e:
        logger.error(str(e))
        return 3
    sha = hashlib.sha256(data).hexdigest()
    rows = bronze_rows(parsed, file_sha256=sha, seen_at=datetime.now(UTC))
    logger.info(
        "{}: {:,} facilities from {:,} export rows (sha256 {})",
        path.name,
        len(rows),
        len(parsed),
        sha[:12],
    )
    if args.dry_run:
        logger.success("Dry run: file parsed; nothing written")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    with psycopg2.connect(_dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        cur.execute(
            f"SELECT count(*) FROM {TABLE} WHERE last_seen_at = (SELECT max(last_seen_at) FROM {TABLE})"
        )
        listed = cur.fetchone()[0]
        if not (args.force or listed == 0 or len(rows) >= listed * args.min_ratio):
            logger.error(
                "{:,} facilities vs {:,} last load; likely truncated. Use --force.",
                len(rows),
                listed,
            )
            return 4
        execute_values(cur, UPSERT_SQL, rows, page_size=2000)
        conn.commit()
    logger.success("Loaded {:,} SAMHSA treatment facilities into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
