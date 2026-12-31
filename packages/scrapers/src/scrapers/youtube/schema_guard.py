"""Skip startup DDL that would queue behind long reads of the bronze YouTube tables (#534).

The catalog and caption loaders "ensure" their columns with ``ALTER TABLE … ADD COLUMN IF
NOT EXISTS`` every time they start. Postgres takes an ACCESS EXCLUSIVE lock for that ALTER
before it checks whether the column exists, so a loader that starts during a long read (a
dbt build of ``event_documents`` reading ``bronze_event_youtube``) waits behind it, and every
later reader of the table, the API included, waits behind the loader.

These helpers look in the catalog first and run DDL only when something is missing, under a
short ``lock_timeout`` so a missing column can never stall the warehouse either.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

DDL_LOCK_TIMEOUT = "5s"


def missing_columns(conn: Any, schema: str, table: str, columns: Iterable[str]) -> list[str]:
    """Return the names in ``columns`` that ``schema.table`` lacks (all of them if the table is missing)."""
    wanted = list(columns)
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s AND column_name = ANY(%s)
            """,
            (schema, table, wanted),
        )
        present = {row[0] for row in cur.fetchall()}
    finally:
        cur.close()
    return [c for c in wanted if c not in present]


def index_exists(conn: Any, schema: str, index_name: str) -> bool:
    """True when an index named ``index_name`` exists in ``schema``."""
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT 1 FROM pg_indexes WHERE schemaname = %s AND indexname = %s",
            (schema, index_name),
        )
        return cur.fetchone() is not None
    finally:
        cur.close()


def is_base_table(conn: Any, relation: str) -> bool:
    """True when ``relation`` (resolved on the search path) is a table, not a view or missing."""
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT c.relkind FROM pg_class c WHERE c.oid = to_regclass(%s)",
            (relation,),
        )
        row = cur.fetchone()
    finally:
        cur.close()
    return bool(row) and row[0] in ("r", "p")


def create_if_missing(
    conn: Any, ddl: str, columns: Mapping[str, Iterable[str]] | None = None, indexes: Iterable[str] = ()
) -> bool:
    """Run ``ddl`` only when a table ("schema.name"), one of its columns or an index is missing (#5725).

    Nothing missing: two or three catalog reads and no lock, so a dbt build reading the table is never waited for.
    Something missing: one transaction under the short lock timeout, which fails rather than holding up the readers
    behind it. Call it before other work on ``conn``: it ends the open transaction. True when the DDL ran.
    """
    missing = any(missing_columns(conn, *name.split(".", 1), cols) for name, cols in (columns or {}).items()) or any(
        not index_exists(conn, *index.split(".", 1)) for index in indexes
    )
    if not missing:
        return False
    autocommit = conn.autocommit
    if autocommit:
        conn.autocommit = False
    try:
        with conn.cursor() as cur:
            set_local_lock_timeout(cur)
            cur.execute(ddl)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if autocommit:
            conn.autocommit = True
    return True


def set_local_lock_timeout(cur: Any, timeout: str = DDL_LOCK_TIMEOUT) -> None:
    """Bound how long DDL in the current transaction waits for its lock."""
    cur.execute("SELECT set_config('lock_timeout', %s, true)", (timeout,))
