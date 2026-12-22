"""Migration 126 creates the private `ops` schema and the API's group roles (#4169).

Runs migrations 112 and 126 (twice) on a throwaway database and checks the grants:
nothing on `ops` for PUBLIC or public_reader, tables in `ops` open only to api_admin,
api_public reaches the schema but no table, agile_reviewer gets nothing on `ops`.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "packages/hosting/scripts/neon/migrations"
DB_NAME = "ops_roles_test_4169"
ROLES = ("api_public", "api_admin", "agile_reviewer")
M112 = "112_create_public_reader_role.sql"
M126 = "126_create_ops_schema_and_api_roles.sql"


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
    asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME}", f"CREATE DATABASE {DB_NAME}"))
    dsn = _dsn_for(seeded_db, DB_NAME)
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


def _priv(dsn: str, role: str, obj: str, priv: str, kind: str = "table") -> bool:
    fn = "has_table_privilege" if kind == "table" else "has_schema_privilege"
    rows = asyncio.run(_fetch(dsn, f"SELECT {fn}($1, $2, $3) AS ok", role, obj, priv))
    return rows[0]["ok"]


def test_migration_is_idempotent_and_roles_are_plain_groups(ops_db):
    asyncio.run(_run(ops_db, _migration(M112), _migration(M126)))
    asyncio.run(_run(ops_db, _migration(M126)))  # a second run changes nothing and doesn't fail

    rows = asyncio.run(
        _fetch(
            ops_db,
            "SELECT rolname, rolcanlogin, rolsuper, rolcreaterole, rolcreatedb, rolbypassrls "
            "FROM pg_roles WHERE rolname = ANY($1) ORDER BY rolname",
            list(ROLES),
        )
    )
    assert [r["rolname"] for r in rows] == sorted(ROLES)
    for r in rows:
        assert not (
            r["rolcanlogin"] or r["rolsuper"] or r["rolcreaterole"] or r["rolcreatedb"] or r["rolbypassrls"]
        ), r["rolname"]


def test_grants_on_ops(ops_db):
    asyncio.run(_run(ops_db, _migration(M112), _migration(M126)))
    asyncio.run(_run(ops_db, _migration(M126)))
    # A table created after the migration picks up the default privileges.
    asyncio.run(_run(ops_db, "CREATE TABLE ops.speaker_claim (id serial PRIMARY KEY, note text)"))

    # PUBLIC has no entry on the schema or the table (an entry with an empty grantee shows as "=...").
    for query in (
        "SELECT nspacl::text AS acl FROM pg_namespace WHERE nspname = 'ops'",
        "SELECT relacl::text AS acl FROM pg_class WHERE oid = 'ops.speaker_claim'::regclass",
    ):
        acl = asyncio.run(_fetch(ops_db, query))[0]["acl"] or ""
        assert "{=" not in acl and ",=" not in acl, acl
        assert "public_reader" not in acl, acl

    assert not _priv(ops_db, "public_reader", "ops", "USAGE", "schema")
    assert not _priv(ops_db, "public_reader", "ops.speaker_claim", "SELECT")

    # api_public reaches the schema, no table.
    assert _priv(ops_db, "api_public", "ops", "USAGE", "schema")
    for p in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        assert not _priv(ops_db, "api_public", "ops.speaker_claim", p), p

    # api_admin reads and writes.
    for p in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        assert _priv(ops_db, "api_admin", "ops.speaker_claim", p), p

    # agile_reviewer gets nothing on ops.
    assert not _priv(ops_db, "agile_reviewer", "ops", "USAGE", "schema")
    assert not _priv(ops_db, "agile_reviewer", "ops.speaker_claim", "SELECT")


def test_logins_read_public_serving_relations(ops_db):
    asyncio.run(
        _run(
            ops_db,
            _migration(M112),
            _migration(M126),
            "CREATE TABLE public.follow_daily_count (day date, n integer)",
            "GRANT SELECT ON public.follow_daily_count TO public_reader",
        )
    )
    for role in ROLES:
        assert _priv(ops_db, role, "public.follow_daily_count", "SELECT"), role
