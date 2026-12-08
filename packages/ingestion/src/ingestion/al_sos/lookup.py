"""Load the Alabama SOS County Official Lookup into bronze (#2538, Phase 2).

Source: https://www.sos.alabama.gov/city-county-lookup. Reader: ``scrapers.al_sos.lookup``.

* ``bronze.bronze_al_sos_office`` (PK ``office_id`` = sha1 of page, office title, county, physical address)

Upserts in place; nothing is dropped. Offices are official courthouse addresses. No ``contact_official`` leg yet
(follow-up once dbt is free).

Run::

    python -m ingestion.al_sos.lookup --dry-run
    python -m ingestion.al_sos.lookup
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from datetime import UTC, datetime

from dotenv import load_dotenv
from loguru import logger
from scrapers.al_sos.lookup import CACHE_DIR, fetch_entries

TABLE = "bronze.bronze_al_sos_office"
ROOT = CACHE_DIR.parents[2]

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {TABLE} (
        office_id text primary key,
        page text not null,
        office_title text not null,
        name text,
        physical_address text,
        mailing_address text,
        county text,
        city text,
        phone text,
        website_url text,
        source_url text not null,
        fetched_at timestamptz not null
    )""",
]
COLS = (
    "office_id", "page", "office_title", "name", "physical_address", "mailing_address",
    "county", "city", "phone", "website_url", "source_url", "fetched_at",
)  # fmt: skip


def office_id(row: dict) -> str:
    key = "|".join(
        (
            row["page"],
            row["office_title"],
            row.get("county") or "",
            row.get("physical_address") or "",
        )
    )
    return hashlib.sha1(key.lower().encode()).hexdigest()


def to_rows(entries: list[dict], fetched_at: datetime) -> list[dict]:
    """Stamp ids and time; the same office seen on an aggregate and a county page stays distinct by ``page``."""
    rows: dict[str, dict] = {}
    for e in entries:
        r = {**e, "fetched_at": fetched_at}
        r["office_id"] = office_id(r)
        rows[r["office_id"]] = r
    return list(rows.values())


def upsert(conn, rows: list[dict]) -> int:
    from psycopg2.extras import execute_values

    updates = ", ".join(f"{c} = excluded.{c}" for c in COLS if c != "office_id")
    sql = (
        f"insert into {TABLE} ({', '.join(COLS)}) values %s "
        f"on conflict (office_id) do update set {updates}"
    )
    with conn.cursor() as cur:
        for stmt in DDL:
            cur.execute(stmt)
        execute_values(cur, sql, [tuple(r.get(c) for c in COLS) for r in rows])
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--dry-run", action="store_true", help="fetch and parse, write nothing"
    )
    ap.add_argument(
        "--refresh", action="store_true", help="refetch pages already cached"
    )
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    rows = to_rows(fetch_entries(refresh=args.refresh), datetime.now(UTC))
    by_title = Counter(r["office_title"] for r in rows)
    logger.info("{:,} offices: {}", len(rows), dict(by_title))
    if args.dry_run:
        logger.success("Dry run: nothing written")
        return 0
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        upsert(conn, rows)
    finally:
        conn.close()
    logger.success("Upserted {:,} rows into {}", len(rows), TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
