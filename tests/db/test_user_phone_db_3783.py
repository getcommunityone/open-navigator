"""#3783: migration 122 on Postgres: keys, CHECKs, the unique number, and the account-deletion cascade.

Runs 122 on a fresh database inside the throwaway cluster (``phone_test``; the shared seed database is not touched),
with synthetic users and the reserved 555-01xx numbers. No text is sent.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

pytestmark = pytest.mark.db

MIGRATIONS = (
    Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
)
DB_NAME = "phone_test"
BASE = """
CREATE TABLE "user" (user_id SERIAL PRIMARY KEY, username TEXT);
INSERT INTO "user" (username) VALUES ('test-user-1'), ('test-user-2');
"""
PHONE_ROW = "INSERT INTO user_phone (user_id, phone_e164, consent_at, consent_version) VALUES ({uid}, '{phone}', now(), '2027-01')"


def _migration() -> str:
    [found] = sorted(MIGRATIONS.glob("122_*.sql"))
    return found.read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _value(dsn: str, sql: str):
    conn = await asyncpg.connect(dsn)
    try:
        return await conn.fetchval(sql)
    finally:
        await conn.close()


async def _rejected(dsn: str, sql: str) -> bool:
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute(sql)
    except (
        asyncpg.CheckViolationError,
        asyncpg.UniqueViolationError,
        asyncpg.ForeignKeyViolationError,
    ):
        return True
    finally:
        await conn.close()
    return False


@pytest.fixture()
def phone_db(seeded_db):
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME}",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = _dsn_for(seeded_db, DB_NAME)
    # Twice: the migration is safe to run more than once.
    asyncio.run(_run(dsn, BASE, _migration(), _migration()))
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


def test_keys_and_checks(phone_db) -> None:
    asyncio.run(_run(phone_db, PHONE_ROW.format(uid=1, phone="+12055550100")))
    # One row per reader, one reader per number, E.164 only, a real user only.
    assert asyncio.run(
        _rejected(phone_db, PHONE_ROW.format(uid=1, phone="+12055550101"))
    )
    assert asyncio.run(
        _rejected(phone_db, PHONE_ROW.format(uid=2, phone="+12055550100"))
    )
    assert asyncio.run(_rejected(phone_db, PHONE_ROW.format(uid=2, phone="2055550101")))
    assert asyncio.run(
        _rejected(phone_db, PHONE_ROW.format(uid=99, phone="+12055550102"))
    )
    send = "INSERT INTO text_send (user_id, period_key, status, segments) VALUES (1, '2027-01-05', '{status}', 1)"
    asyncio.run(_run(phone_db, send.format(status="sent")))
    assert asyncio.run(_rejected(phone_db, send.format(status="failed")))  # one a day
    assert asyncio.run(
        _rejected(
            phone_db,
            "INSERT INTO text_send (user_id, period_key, status) VALUES (1, '2027-01-06', 'queued')",
        )
    )


def test_deleting_the_account_deletes_the_number_and_texts(phone_db) -> None:
    asyncio.run(
        _run(
            phone_db,
            PHONE_ROW.format(uid=1, phone="+12055550100"),
            PHONE_ROW.format(uid=2, phone="+12055550101"),
            "INSERT INTO text_send (user_id, period_key, status) VALUES (1, '2027-01-05', 'sent')",
            'DELETE FROM "user" WHERE user_id = 1',
        )
    )
    assert (
        asyncio.run(
            _value(phone_db, "SELECT count(*) FROM user_phone WHERE user_id = 1")
        )
        == 0
    )
    assert (
        asyncio.run(
            _value(phone_db, "SELECT count(*) FROM text_send WHERE user_id = 1")
        )
        == 0
    )
    assert asyncio.run(_value(phone_db, "SELECT count(*) FROM user_phone")) == 1


def test_text_send_holds_no_number(phone_db) -> None:
    cols = asyncio.run(
        _value(
            phone_db,
            "SELECT string_agg(column_name, ',') FROM information_schema.columns WHERE table_name = 'text_send'",
        )
    )
    assert "phone" not in cols
