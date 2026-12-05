"""#1629: following a tag stores a row on Postgres; the social_follows CHECK used to reject 'tag'.

Migration 085 created ``social_follows`` with ``CHECK (target_type IN ('user','official','organization','cause'))``,
and 093 / 099 moved organizations and causes to text keys but never widened it, so ``POST /api/social/follow/tag/…``
failed with a CHECK violation (500). These tests run the real migrations, in order, on a fresh database inside the
throwaway cluster (``social_follows_test``; the shared seed database is not touched), then call the route.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.models import SocialFollow
from api.routes import social

pytestmark = pytest.mark.db

MIGRATIONS = Path(__file__).resolve().parents[2] / "packages/hosting/scripts/neon/migrations"
DB_NAME = "social_follows_test"
TAG_ID = "everyorg|climate"


def _migration(prefix: str) -> str:
    found = sorted(MIGRATIONS.glob(f"{prefix}_*.sql"))
    assert len(found) == 1, f"expected one migration {prefix}_*.sql, found {[p.name for p in found]}"
    return found[0].read_text(encoding="utf-8")


def _dsn_for(dsn: str, db: str) -> str:
    parts = urlsplit(dsn)
    return urlunsplit(parts._replace(path=f"/{db}"))


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


async def _fetch(dsn: str, sql: str) -> list[dict]:
    conn = await asyncpg.connect(dsn)
    try:
        return [dict(r) for r in await conn.fetch(sql)]
    finally:
        await conn.close()


# The tables the follow migrations and the route read, with only the columns they use. Synthetic rows.
BASE = """
CREATE TABLE "user" (user_id SERIAL PRIMARY KEY, username TEXT);
CREATE TABLE tag (
    tag_id TEXT PRIMARY KEY, label TEXT, description TEXT, category TEXT, breadcrumb TEXT, icon TEXT,
    source_code TEXT, vocabulary TEXT
);
INSERT INTO "user" (username) VALUES ('test-user-1');
INSERT INTO tag (tag_id, label, source_code, vocabulary) VALUES ('everyorg|climate', 'Climate', 'climate', 'everyorg');
"""


@pytest.fixture()
def follows_db(seeded_db):
    """A new database with 085, 093 and 099 applied, as a database that ran them has it. Dropped afterwards."""
    asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME}", f"CREATE DATABASE {DB_NAME}"))
    dsn = _dsn_for(seeded_db, DB_NAME)
    asyncio.run(_run(dsn, BASE, _migration("085"), _migration("093"), _migration("099")))
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


def _check_def(dsn: str) -> str:
    rows = asyncio.run(_fetch(
        dsn,
        "SELECT pg_get_constraintdef(oid) AS def FROM pg_constraint "
        "WHERE conrelid = 'public.social_follows'::regclass AND contype = 'c'",
    ))
    assert len(rows) == 1, rows
    return rows[0]["def"]


def _follow(dsn: str) -> tuple[object, list[dict]]:
    """Call the route as the seeded user, with a real SQLAlchemy session on ``dsn``. Returns its answer and the rows."""
    parts = urlsplit(dsn)
    query = dict(p.split("=", 1) for p in parts.query.split("&"))
    engine = create_engine(
        f"postgresql+psycopg2://postgres@/{DB_NAME}",
        connect_args={"host": query["host"], "port": query["port"]},
    )
    session = sessionmaker(bind=engine)()
    try:
        user = SimpleNamespace(user_id=1)
        try:
            answer = asyncio.run(social.follow_tag(TAG_ID, current_user=user, db=session))
        except HTTPException as exc:
            answer = exc
        rows = [
            {"target_type": f.target_type, "target_uid": f.target_uid, "target_id": f.target_id}
            for f in session.query(SocialFollow).all()
        ]
        return answer, rows
    finally:
        session.close()
        engine.dispose()


def test_before_the_fix_the_check_rejects_a_tag_follow(follows_db):
    """The bug, as it stands on a database that ran 085, 093 and 099: the route answers 500 and stores nothing."""
    assert "'tag'" not in _check_def(follows_db)
    answer, rows = _follow(follows_db)
    assert isinstance(answer, HTTPException) and answer.status_code == 500
    assert rows == []


def test_after_the_new_migration_a_tag_follow_is_stored(follows_db):
    asyncio.run(_run(follows_db, _migration("117")))
    check = _check_def(follows_db)
    for allowed in ("user", "official", "organization", "tag"):
        assert f"'{allowed}'" in check
    assert "'cause'" not in check  # no cause rows were left, so the retired type goes

    answer, rows = _follow(follows_db)
    assert not isinstance(answer, HTTPException), answer
    assert answer.following is True and answer.follower_count == 1
    assert answer.message == "Successfully followed tag"
    assert rows == [{"target_type": "tag", "target_uid": TAG_ID, "target_id": None}]

    again, rows = _follow(follows_db)
    assert again.message == "Already following this tag" and len(rows) == 1


def test_the_new_migration_keeps_cause_while_cause_rows_remain(follows_db):
    """099 converts or deletes cause follows. Where one is still there (099 not run, or rolled back), the new CHECK keeps
    'cause' so the migration cannot fail on that row; re-running 099 then converts it."""
    asyncio.run(_run(
        follows_db,
        "INSERT INTO social_follows (follower_id, target_type, target_id) VALUES (1, 'cause', 7)",
        _migration("117"),
    ))
    check = _check_def(follows_db)
    assert "'tag'" in check and "'cause'" in check


def test_the_new_migration_can_run_twice(follows_db):
    asyncio.run(_run(follows_db, _migration("117"), _migration("117")))
    assert "'tag'" in _check_def(follows_db)
