"""The served data's version, for the response cache (#3532).

Postgres counts every row written to each table (`pg_stat_user_tables`). Their sum over the schemas the API reads changes
whenever dbt rebuilds or a publish loads a served table, and not when the site only reads. The response cache asks this
at most once a minute per worker: while it answers, answers are kept for hours and dropped the moment the data changes.
One query over the catalogue statistics, about 17 ms on the local warehouse (14 Dec 2026). Any failure returns None and
the cache falls back to its plain five minutes.
"""

from __future__ import annotations

from loguru import logger

from api.database import DB_SCHEMA

DATA_VERSION_SQL = """
SELECT coalesce(sum(n_tup_ins + n_tup_upd + n_tup_del), 0)::bigint
FROM pg_stat_user_tables
WHERE schemaname = ANY($1::text[])
"""


async def served_data_version() -> int | None:
    """The sum of rows written to the served schemas' tables, or None when it can't be read."""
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
    return int(v) if v is not None else None
