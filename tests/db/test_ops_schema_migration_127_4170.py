"""Migration 127 moves admin-only tables into `ops` and creates ops.speaker_claim_approved_action (#4170)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "packages/hosting/scripts/neon/migrations"
DB_NAME = "ops_move_test_4170"
M112 = "112_create_public_reader_role.sql"
M126 = "126_create_ops_schema_and_api_roles.sql"
M127 = "127_move_admin_tables_to_ops.sql"

MOVED_TABLES = (
    "speaker_claim",
    "person_claim",
    "person_profile_edit",
    "community_site_claim",
    "obituary_removal_request",
    "contact_submission",
    "job_application_link",
    "obituary_partner",
    "error_report",
    "obituary",
    "city_question_reply",
    "community_site_statement",
    "newsletter_signup",
    "email_send",
    "text_send",
    "alert_match",
)


def _migration(name: str) -> str:
    path = MIGRATIONS / name
    assert path.exists(), name
    return path.read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _fetch(dsn: str, query: str, *args):
    conn = await asyncpg.connect(dsn)
    try:
        return await conn.fetch(query, *args)
    finally:
        await conn.close()


@pytest.fixture()
def ops_db(seeded_db):
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME}",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = _dsn_for(seeded_db, DB_NAME)
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


def _seed_public_tables(dsn: str) -> None:
    stmts = [
        """
        CREATE TABLE public.speaker_claim (
            speaker_claim_id serial PRIMARY KEY,
            public_comment_id text,
            requested_action text NOT NULL,
            status text NOT NULL
        )
        """,
        (
            "INSERT INTO public.speaker_claim (public_comment_id, requested_action, status) VALUES "
            "('c1', 'hide', 'approved'), "
            "('c1', 'remove', 'approved'), "
            "('c2', 'hide', 'approved'), "
            "('c3', 'remove', 'pending'), "
            "('c4', 'hide', 'rejected'), "
            "('c5', 'claim', 'approved')"
        ),
    ]
    for tbl in MOVED_TABLES:
        if tbl == "speaker_claim":
            continue
        stmts.append(f"CREATE TABLE public.{tbl} (id serial PRIMARY KEY)")
    asyncio.run(_run(dsn, *stmts))


def _priv(dsn: str, role: str, obj: str, priv: str, kind: str = "table") -> bool:
    fn = "has_table_privilege" if kind == "table" else "has_schema_privilege"
    rows = asyncio.run(_fetch(dsn, f"SELECT {fn}($1, $2, $3) AS ok", role, obj, priv))
    return rows[0]["ok"]


def test_migration_127_moves_tables_is_idempotent_and_scopes_view(ops_db):
    _seed_public_tables(ops_db)
    asyncio.run(_run(ops_db, _migration(M112), _migration(M126), _migration(M127)))
    asyncio.run(_run(ops_db, _migration(M127)))  # idempotent second run

    for tbl in MOVED_TABLES:
        in_public = asyncio.run(
            _fetch(
                ops_db, "SELECT to_regclass($1) IS NOT NULL AS exists", f"public.{tbl}"
            )
        )[0]["exists"]
        in_ops = asyncio.run(
            _fetch(ops_db, "SELECT to_regclass($1) IS NOT NULL AS exists", f"ops.{tbl}")
        )[0]["exists"]
        assert not in_public, f"public.{tbl} should have moved"
        assert in_ops, f"ops.{tbl} missing"

        assert not _priv(ops_db, "public_reader", f"ops.{tbl}", "SELECT"), tbl
        assert not _priv(ops_db, "api_public", f"ops.{tbl}", "SELECT"), tbl
        assert _priv(ops_db, "api_admin", f"ops.{tbl}", "SELECT"), tbl
        assert _priv(ops_db, "api_admin", f"ops.{tbl}", "INSERT"), tbl
        assert _priv(ops_db, "api_admin", f"ops.{tbl}", "UPDATE"), tbl
        assert _priv(ops_db, "api_admin", f"ops.{tbl}", "DELETE"), tbl

    assert not _priv(ops_db, "public_reader", "ops", "USAGE", "schema")
    assert not _priv(
        ops_db, "public_reader", "ops.speaker_claim_approved_action", "SELECT"
    )
    assert _priv(ops_db, "api_public", "ops.speaker_claim_approved_action", "SELECT")
    assert _priv(ops_db, "api_admin", "ops.speaker_claim_approved_action", "SELECT")

    rows = asyncio.run(
        _fetch(
            ops_db,
            "SELECT public_comment_id, action FROM ops.speaker_claim_approved_action ORDER BY public_comment_id",
        )
    )
    assert [(r["public_comment_id"], r["action"]) for r in rows] == [
        ("c1", "remove"),
        ("c2", "hide"),
    ]
