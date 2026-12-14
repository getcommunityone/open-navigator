"""The served data's version, for the response cache (#3532).

Postgres counts every row written to each table (`pg_stat_user_tables`). The version is a hash of each served table's id
and its write count: an insert, update or delete changes a count, and a dbt rebuild makes a new table with a new id (a
plain sum would miss a rebuild that writes as many rows as the table it replaces). Reads change nothing. The response cache asks this
only on a miss, at most once a minute per worker, never on a HIT (#3538): while it answers, answers are kept for hours
and dropped when a miss finds the data changed. One query over the catalogue statistics, about 20 ms on the local
warehouse (14 Dec 2026). Any failure returns None and the cache falls back to its plain five minutes.

The hash leaves out `RUNTIME_WRITTEN_TABLES`, the tables the API itself writes while it runs (#3538): sign-ins, stance
answers, donations, contact forms, follows, claims, alerts and the meeting-document gap cache. None of them feeds a
cached answer, and counting them dropped the whole cache on every signed-in request (`user.last_login`), so each key
was read from the database again.
"""

from __future__ import annotations

from loguru import logger

from api.database import DB_SCHEMA

#: Tables in `public` (or the data schema) the API writes at runtime (#3538). Found by reading every INSERT, UPDATE,
#: DELETE and ORM commit under api/ (14 Dec 2026). A new runtime-written table belongs here; the test
#: `tests/test_data_version_3538.py` fails when an ORM model or an `INSERT INTO public.<t>` isn't listed.
#: Tables the API writes in `bronze` (read-review labels, meeting-kind overrides, batch-job runs, transcript fetch
#: attempts, website and meeting lookup, manual recordings) are already outside the hashed schemas.
RUNTIME_WRITTEN_TABLES: tuple[str, ...] = (
    # ORM models (api/models.py)
    "user",  # last_login on every signed-in request (api/auth.py)
    "contact_oauth_state",
    "contact_submission",
    "social_follows",
    "user_locations",
    "user_lens_prefs",
    "user_signal_prefs",
    "proximity_alerts",
    "job_application_link",
    "person_claim",
    "person_profile_edit",
    # raw SQL writes
    "stance_response",  # api/routes/stance.py
    "stance_choice_response",  # api/routes/stance.py
    "donation_action",  # api/routes/donations.py
    "meeting_document_gap_cache",  # api/routes/meeting_comparison.py
)

DATA_VERSION_SQL = """
SELECT md5(coalesce(string_agg(relid::text || ':' || (n_tup_ins + n_tup_upd + n_tup_del)::text, ',' ORDER BY relid), ''))
FROM pg_stat_user_tables
WHERE schemaname = ANY($1::text[])
  AND relname <> ALL($2::text[])
"""


async def served_data_version() -> str | None:
    """A hash of the served tables' ids and write counts, or None when it can't be read."""
    from api.routes.search_postgres import (
        get_db_pool,  # the shared pool; imported late, as the routes do
    )

    try:
        pool = await get_db_pool()
        async with pool.acquire(timeout=5) as conn:
            v = await conn.fetchval(
                DATA_VERSION_SQL,
                sorted({DB_SCHEMA, "public"}),
                list(RUNTIME_WRITTEN_TABLES),
                timeout=5,
            )
    except Exception as exc:  # noqa: BLE001 - the cache treats None as "not known"
        logger.warning("data version unavailable: {}", exc)
        return None
    return str(v) if v is not None else None
