"""The served data's version, for the response cache (#3532).

Postgres counts every row written to each table (`pg_stat_user_tables`). The version is a hash of each served table's id
and its write count: an insert, update or delete changes a count, and a dbt rebuild makes a new table with a new id (a
plain sum would miss a rebuild that writes as many rows as the table it replaces). Reads change nothing. The response cache asks this
at most once a minute per worker: while it answers, answers are kept for hours and dropped the moment the data changes.
One query over the catalogue statistics, about 20 ms on the local warehouse (14 Dec 2026). Any failure returns None and
the cache falls back to its plain five minutes.
"""

from __future__ import annotations

from loguru import logger

from api.database import DB_SCHEMA

DATA_VERSION_SQL = """
SELECT md5(coalesce(string_agg(relid::text || ':' || (n_tup_ins + n_tup_upd + n_tup_del)::text, ',' ORDER BY relid), ''))
FROM pg_stat_user_tables
WHERE schemaname = ANY($1::text[])
"""


async def served_data_version() -> str | None:
    """A hash of the served tables' ids and write counts, or None when it can't be read."""
    from api.routes.search_postgres import (
        get_db_pool,  # the shared pool; imported late, as the routes do
    )

    try:
        pool = await get_db_pool()
        async with pool.acquire(timeout=5) as conn:
            v = await conn.fetchval(DATA_VERSION_SQL, sorted({DB_SCHEMA, "public"}), timeout=5)
    except Exception as exc:  # noqa: BLE001 - the cache treats None as "not known"
        logger.warning("data version unavailable: {}", exc)
        return None
    return str(v) if v is not None else None
