"""The served data's version, for the response cache (#3532).

Postgres counts every row written to each table (`pg_stat_user_tables`). The version is a hash of each served table's id
and its write count: an insert, update or delete changes a count, and a dbt rebuild makes a new table with a new id (a
plain sum would miss a rebuild that writes as many rows as the table it replaces). Reads change nothing. The response cache asks this
only on a miss, at most once a minute per worker, never on a HIT (#3538): while it answers, answers are kept for hours
and dropped when a miss finds the data changed. One query over the catalogue statistics, about 20 ms on the local
warehouse (14 Dec 2026). Any failure returns None and the cache falls back to its plain five minutes.

The hash leaves out `RUNTIME_WRITTEN_TABLES`, the tables the API itself writes while it runs that no cached route reads
(#3538): sign-ins, stance answers, donations, contact forms, follows, claims and alerts. Counting them dropped the whole
cache on every signed-in request (`user.last_login`), so each key was read from the database again. The stance answers
feed the stance results, so `/api/stance` is not a cached prefix (api/main.py): a results answer carries the reader's
own answer and live tallies.

`RUNTIME_WRITTEN_SERVED_TABLES` are written at runtime but read by a cached route, so they stay in the hash: the
meeting-document gap cache (the Raised Eyebrows lens on `/api/lenses`) and the job application links
(`/api/data-centers/application-links`). Both change rarely (a reader's billed gap check, an admin's edit), so they
don't churn the cache. `tests/test_data_version_3538.py` fails when a cached route reads a table that is left out.
"""

from __future__ import annotations

import os
from pathlib import Path

from loguru import logger

from api.database import DB_SCHEMA

#: Default local stamp file written by `POST /api/admin/cache-version` (#3551).
DEFAULT_VERSION_STAMP_NAME = "data_version.txt"


def version_stamp_file(shared_dir: str | Path | None = None) -> Path:
    """Path to the local data-version stamp file (no DB call on boot, #3551)."""
    env_path = os.getenv("API_DATA_VERSION_FILE", "").strip()
    if env_path:
        return Path(env_path)
    if shared_dir:
        return Path(shared_dir) / DEFAULT_VERSION_STAMP_NAME
    import tempfile

    return Path(tempfile.gettempdir()) / "open-navigator-response-cache-api" / DEFAULT_VERSION_STAMP_NAME


def boot_data_version(stamp_file: Path | None = None) -> str | None:
    """Read the data version at API boot from `API_DATA_VERSION` or the local stamp file (#3551).

    Never queries Postgres so a sleeping database (Lakebase) stays asleep on boot.
    """
    env_val = os.getenv("API_DATA_VERSION", "").strip()
    if env_val:
        return env_val
    path = stamp_file or version_stamp_file()
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text or None

#: Tables in `public` (or the data schema) the API writes at runtime (#3538). Found by reading every INSERT, UPDATE,
#: DELETE and ORM commit under api/ (14 Dec 2026). A new runtime-written table belongs here, or in
#: `RUNTIME_WRITTEN_SERVED_TABLES` when a cached route reads it; the test `tests/test_data_version_3538.py` fails when an
#: ORM model or an `INSERT INTO public.<t>` is on neither list, or when a cached route reads a table on this one.
#: Tables the API writes in `bronze` (read-review labels, meeting-kind overrides, batch-job runs, transcript fetch
#: attempts, website and meeting lookup, manual recordings) are already outside the hashed schemas.
RUNTIME_WRITTEN_TABLES: tuple[str, ...] = (
    # ORM models (api/models.py)
    "user",  # last_login on every signed-in request (api/auth.py)
    "contact_oauth_state",
    "contact_submission",
    "city_question_ask",  # #4059: no cached route reads either table
    "city_question_reply",
    "social_follows",
    "user_locations",
    "user_lens_prefs",
    "user_signal_prefs",
    "proximity_alerts",
    "person_claim",
    "person_profile_edit",
    "speaker_claim",  # #1064: a resident's request on their quoted comment; no cached route reads it
    # email (#3576): unsubscribe writes the preference and event rows; the email jobs write sends and matches
    "user_email_pref",
    "email_send",
    "alert_match",
    "email_unsubscribe_event",
    # texts (#3783): the phone routes write the reader's number; the text job writes each day's send
    "user_phone",
    "text_send",
    # #4216: the block group a reader follows; written by /api/me/neighborhood, no cached route reads it
    "user_neighborhood",
    # #4251: pending email-only newsletter sign-ups; written by POST /api/newsletter/*, no cached route reads it
    "newsletter_signup",
    # #4284: mistakes readers report; written by POST /api/reports, no cached route reads it
    "error_report",
    # obituaries (#3239): the admin partner route writes partners; no cached route reads either table yet (the public
    # obituary API, #3242, moves `obituary` to RUNTIME_WRITTEN_SERVED_TABLES if its route is cached)
    "obituary_partner",
    # community site takedowns (#3912): written by POST /api/community-sites/{id}/takedown; /api/community-sites is not a
    # cached prefix, so a takedown hides the page at once without touching the hash
    "community_site_takedown",
    # #3912: a government's claim on its community page; no cached route reads it
    "community_site_claim",
    # #4768: hashed partner data-access API keys; written by POST /api/partners/api-key, no cached route reads it
    "partner_api_key",
    # #4770: partner feedback stored privately for moderator triage; no cached route reads it
    "partner_feedback",
    # #3912: a government's own links and description; /api/community-sites is not a cached prefix, so an edit shows
    # at once without touching the hash
    "community_site_statement",
    "obituary",
    # #3243: families' removal requests; admin-only, never on a cached route.
    "obituary_removal_request",
    # raw SQL writes
    "stance_response",  # api/routes/stance.py; /api/stance is not cached
    "stance_choice_response",  # api/routes/stance.py; /api/stance is not cached
    "donation_action",  # api/routes/donations.py
)

#: Tables the API writes at runtime that a cached route reads, so they stay in the hash and a write to them drops the
#: cache at the next miss (#3538 review). Each is written rarely.
RUNTIME_WRITTEN_SERVED_TABLES: tuple[str, ...] = (
    "meeting_document_gap_cache",  # written by POST /api/meeting/{id}/document-gaps; read by GET /api/lenses
    "job_application_link",  # written by the admin application-link routes; read by GET /api/data-centers/application-links
    # #4316: read by GET /api/organizations/claim/from-organization, under the cached /api/organizations prefix; a claim
    # or an edit is rare, so it does not churn the cache
    "organization_claim",
    "organization_profile_edit",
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
