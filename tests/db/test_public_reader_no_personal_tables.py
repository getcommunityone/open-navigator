"""public_reader cannot read the API's runtime tables (#3588).

Applies migrations 112 and 119 on a throwaway database. Serving relations keep
SELECT. Every table named in api/models.py loses it, including one created
after 119, because default privileges no longer grant the role.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = ROOT / "packages/hosting/scripts/neon/migrations"
MODELS = ROOT / "api/models.py"
DB_NAME = "public_reader_runtime_test"
SERVING = "follow_daily_count"


def _migration(prefix: str) -> str:
    found = sorted(MIGRATIONS.glob(f"{prefix}_*.sql"))
    assert len(found) == 1, (
        f"expected one migration {prefix}_*.sql, found {[p.name for p in found]}"
    )
    return found[0].read_text(encoding="utf-8")


def _runtime_tables() -> list[str]:
    names = re.findall(
        r'__tablename__\s*=\s*"([^"]+)"',
        MODELS.read_text(encoding="utf-8"),
    )
    assert names, "api/models.py has no __tablename__"
    return names


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _can_select(dsn: str, table: str) -> bool:
    conn = await asyncpg.connect(dsn)
    try:
        return await conn.fetchval(
            "SELECT has_table_privilege('public_reader', $1, 'SELECT')",
            f'public."{table}"',
        )
    finally:
        await conn.close()


@pytest.fixture()
def reader_db(seeded_db):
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


def test_migration_lists_every_orm_table():
    sql = _migration("119")
    missing = [name for name in _runtime_tables() if f"'{name}'" not in sql]
    assert missing == []


def test_public_reader_cannot_read_runtime_tables(reader_db):
    runtime = _runtime_tables()
    create_serving = f"CREATE TABLE {SERVING} (day date, n integer);"
    create_runtime = "\n".join(
        f'CREATE TABLE "{name}" (id integer);' for name in runtime
    )
    asyncio.run(_run(reader_db, _migration("112"), create_serving, create_runtime))

    # Migration 112's default privilege is why these were readable.
    assert asyncio.run(_can_select(reader_db, "user")) is True
    assert asyncio.run(_can_select(reader_db, SERVING)) is True

    asyncio.run(_run(reader_db, _migration("119")))

    readable = [
        name
        for name in runtime
        if asyncio.run(_can_select(reader_db, name))
    ]
    assert readable == []
    assert asyncio.run(_can_select(reader_db, SERVING)) is True

    # A runtime table created after 119 must not pick up a default grant.
    asyncio.run(
        _run(
            reader_db,
            'DROP TABLE "user_locations"',
            'CREATE TABLE "user_locations" (id integer);',
        )
    )
    assert asyncio.run(_can_select(reader_db, "user_locations")) is False
    assert asyncio.run(_can_select(reader_db, SERVING)) is True
