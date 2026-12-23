"""Schema changes that never queue readers behind an ACCESS EXCLUSIVE lock (#2345).

``ALTER TABLE ... ADD COLUMN IF NOT EXISTS`` takes ACCESS EXCLUSIVE even when the column is
already there, and ``CREATE INDEX IF NOT EXISTS`` takes SHARE (blocks writes) before it looks.
Postgres queues every later lock behind a waiting one, so a loader waiting on a long dbt build
stalls every API read of the table. These helpers read the catalog first (no table lock) and
only run DDL when something is really missing, with a short ``lock_timeout`` and a retry.
"""

from __future__ import annotations

import time
from typing import Iterable, Mapping

from loguru import logger

LOCK_TIMEOUT_MS = 5_000
PAUSE_SECONDS = 5.0
MAX_ATTEMPTS = 12


def _split(qualified: str) -> tuple[str, str]:
    schema, _, name = qualified.rpartition(".")
    return (schema or "public"), name


def missing_columns(cur, table: str, columns: Iterable[str]) -> list[str]:
    """Columns of ``table`` ("schema.name") not yet present. Reads the catalog only."""
    schema, name = _split(table)
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s",
        (schema, name),
    )
    have = {r[0] for r in cur.fetchall()}
    return [c for c in columns if c not in have]


def index_exists(cur, table: str, index_name: str) -> bool:
    schema, _ = _split(table)
    cur.execute(
        "SELECT 1 FROM pg_indexes WHERE schemaname = %s AND indexname = %s",
        (schema, index_name),
    )
    return cur.fetchone() is not None


def _with_retry(cur, sql: str, *, what: str, sleep=time.sleep) -> bool:
    """Run ``sql`` under a short lock_timeout; retry, then give up without waiting."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            cur.execute(f"SET lock_timeout = {LOCK_TIMEOUT_MS}")
            cur.execute(sql)
            return True
        except Exception as exc:  # psycopg2.errors.LockNotAvailable and friends
            if "lock timeout" not in str(exc).lower() and "lock_timeout" not in str(exc).lower():
                raise
            logger.warning("{} busy (attempt {}/{}), retrying", what, attempt, MAX_ATTEMPTS)
            sleep(PAUSE_SECONDS)
        finally:
            try:
                cur.execute("SET lock_timeout = 0")
            except Exception:
                pass
    logger.warning("{} skipped: table stayed locked; the next run will retry", what)
    return False


def ensure_columns(conn, table: str, columns: Mapping[str, str], *, sleep=time.sleep) -> list[str]:
    """Add the columns (name -> SQL type) that are missing. Takes no lock when none are.

    Returns the columns added. Needs an autocommit connection or commits per column itself.
    """
    with conn.cursor() as cur:
        todo = missing_columns(cur, table, columns)
        added: list[str] = []
        for col in todo:
            ok = _with_retry(
                cur,
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {columns[col]}",
                what=f"add column {table}.{col}",
                sleep=sleep,
            )
            conn.commit()
            if ok:
                added.append(col)
        return added


def ensure_index(conn, table: str, index_name: str, definition: str, *, sleep=time.sleep) -> bool:
    """Create the index with CREATE INDEX CONCURRENTLY unless it already exists.

    ``definition`` is the part after ``ON <table>``, e.g. ``"(video_id)"``. Takes no table
    lock when the index exists. CONCURRENTLY cannot run in a transaction, so this switches
    the connection to autocommit for the statement.
    """
    with conn.cursor() as cur:
        exists = index_exists(cur, table, index_name)
    conn.commit()
    if exists:
        return False
    previous = conn.autocommit
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            return _with_retry(
                cur,
                f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {index_name} ON {table} {definition}",
                what=f"index {index_name}",
                sleep=sleep,
            )
    finally:
        conn.autocommit = previous
