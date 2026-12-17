"""#4294: deleting an account on Postgres, before and after migration 132.

Runs in a database of its own inside the throwaway cluster (``seeded_db``). ``speaker_claim`` starts as it was before 132
(``user_id`` required), so the test shows the migration is what lets a hidden name outlive the account. Made-up people.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.account_deletion import delete_account
from api.models import Base, SpeakerClaim, User

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "packages/hosting/scripts/neon/migrations/132_speaker_claim_outlives_account.sql"
DB_NAME = "account_deletion_test"
BEFORE_132 = """
ALTER TABLE speaker_claim ALTER COLUMN user_id SET NOT NULL;
INSERT INTO "user" (user_id, email, is_admin) VALUES (1, 'reader-1@example.test', false), (2, 'reader-2@example.test', false);
INSERT INTO speaker_claim (public_comment_id, comment_source, user_id, requested_action, status, gist, confirms_meeting, created_at, updated_at)
VALUES ('hidden', 'public_comment', 1, 'hide', 'approved', 'what I said', false, now(), now()),
       ('named', 'public_comment', 1, 'claim', 'approved', 'what I said', true, now(), now()),
       ('theirs', 'public_comment', 2, 'hide', 'approved', 'what I said', false, now(), now());
"""


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


def _rows(engine) -> dict[str, tuple[int | None, str | None]]:
    with engine.connect() as conn:
        found = conn.execute(text("SELECT public_comment_id, user_id, gist FROM speaker_claim"))
        return {cid: (uid, gist) for cid, uid, gist in found}


def test_migration_132_lets_a_hidden_name_outlive_the_account(seeded_db) -> None:
    asyncio.run(_run(seeded_db, f"CREATE DATABASE {DB_NAME}"))
    dsn = urlunsplit(urlsplit(seeded_db)._replace(path=f"/{DB_NAME}"))
    engine = create_engine(make_url(dsn).set(drivername="postgresql+psycopg2"))
    try:
        Base.metadata.create_all(engine)
        asyncio.run(_run(dsn, BEFORE_132))
        before = _rows(engine)

        # Without 132 the whole deletion is refused: the account and the request are both still there.
        with Session(engine) as db:
            with pytest.raises(IntegrityError):
                delete_account(db, db.get(User, 1))
                db.commit()
            db.rollback()
        assert _rows(engine) == before

        # Twice: the migration is safe to run more than once.
        sql = MIGRATION.read_text(encoding="utf-8")
        asyncio.run(_run(dsn, sql, sql))
        with Session(engine) as db:
            delete_account(db, db.get(User, 1))
            db.commit()
            assert [u.user_id for u in db.query(User)] == [2]
        assert _rows(engine) == {"hidden": (None, None), "theirs": (2, "what I said")}

        # Any other request still needs an account.
        with Session(engine) as db:
            db.add(
                SpeakerClaim(public_comment_id="x", comment_source="public_comment", user_id=None, requested_action="claim")
            )
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        engine.dispose()
