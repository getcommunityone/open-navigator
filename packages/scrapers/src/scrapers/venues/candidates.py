"""Land discovered venue candidates in bronze (#3380 part 2), local warehouse only.

Re-runs upsert on the primary key; a name that stopped matching keeps its older row (``fetched_at`` says how old).
"""

from __future__ import annotations

from scrapers.venues.bronze import local_dsn

CANDIDATE_TABLE = "bronze.bronze_venue_candidate"
CITY_SITE_TABLE = "bronze.bronze_venue_city_site"
CREATE_SQL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {CANDIDATE_TABLE} (
    source text NOT NULL,
    jurisdiction_id text NOT NULL,
    candidate_key text NOT NULL,
    name text NOT NULL,
    name_variants text[] NOT NULL DEFAULT '{{}}',
    venue_kind text,
    state_code text NOT NULL,
    evidence text[] NOT NULL DEFAULT '{{}}',
    meeting_count integer NOT NULL DEFAULT 0,
    address text,
    page_url text,
    calendar_url text,
    calendar_feed_url text,
    matched_venue_id text,
    fetched_at timestamptz NOT NULL,
    PRIMARY KEY (source, jurisdiction_id, candidate_key)
);
CREATE TABLE IF NOT EXISTS {CITY_SITE_TABLE} (
    jurisdiction_id text PRIMARY KEY,
    state_code text NOT NULL,
    website_url text NOT NULL,
    platform text,
    calendar_url text,
    calendar_feed_url text,
    facilities_url text,
    facility_count integer NOT NULL DEFAULT 0,
    requests integer NOT NULL DEFAULT 0,
    status text NOT NULL,
    fetched_at timestamptz NOT NULL
);
"""
CANDIDATE_COLS = (
    "source", "jurisdiction_id", "candidate_key", "name", "name_variants", "venue_kind", "state_code", "evidence",
    "meeting_count", "address", "page_url", "calendar_url", "calendar_feed_url", "matched_venue_id", "fetched_at",
)  # fmt: skip
CITY_COLS = (
    "jurisdiction_id", "state_code", "website_url", "platform", "calendar_url", "calendar_feed_url", "facilities_url",
    "facility_count", "requests", "status", "fetched_at",
)  # fmt: skip


def _upsert(table: str, cols: tuple[str, ...], pk: tuple[str, ...]) -> str:
    sets = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c not in pk)
    return (
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(f'%({c})s' for c in cols)}) "
        f"ON CONFLICT ({', '.join(pk)}) DO UPDATE SET {sets}"
    )


def _load(
    table: str,
    cols: tuple[str, ...],
    pk: tuple[str, ...],
    rows: list[dict],
    dsn: str | None,
) -> int:
    import psycopg2

    sql = _upsert(table, cols, pk)
    with psycopg2.connect(local_dsn(dsn)) as conn, conn.cursor() as cur:
        cur.execute(CREATE_SQL)
        for r in rows:
            cur.execute(sql, r)
    return len(rows)


def load_candidates(rows: list[dict], dsn: str | None) -> int:
    return _load(
        CANDIDATE_TABLE,
        CANDIDATE_COLS,
        ("source", "jurisdiction_id", "candidate_key"),
        rows,
        dsn,
    )


def load_city_sites(rows: list[dict], dsn: str | None) -> int:
    return _load(CITY_SITE_TABLE, CITY_COLS, ("jurisdiction_id",), rows, dsn)
