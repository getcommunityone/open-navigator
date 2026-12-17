"""#4294: a reader deletes their own account (api/routes/account.py, api/account_deletion.py).

Offline: an in-memory SQLite copy of every table that names a user, with foreign keys on so the cascades are real. The
people, emails and ids are made up for the test.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.account_deletion import _missing_table
from api.auth import create_access_token
from api.database import get_db
from api.models import (
    Base,
    ContactSubmission,
    NewsletterSignup,
    SocialFollow,
    SpeakerClaim,
    User,
    UserLocation,
    UserPhone,
)
from api.routes import account

EMAIL = "Reader-1@example.test"
URL = "/api/me"


def _user_fks():
    """Every (table, foreign key) in the models that points at ``user``."""
    return [
        (table, fk)
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
        if fk.column.table.name == "user"
    ]


def _open(**tables_kw):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    tables = [User.__table__, NewsletterSignup.__table__, ContactSubmission.__table__]
    tables += [t for t in {table.name: table for table, _ in _user_fks()}.values() if t.name not in tables_kw.get("skip", ())]
    Base.metadata.create_all(engine, tables=tables)
    db = sessionmaker(bind=engine)()
    db.add_all([User(user_id=1, email=EMAIL), User(user_id=2, email="reader-2@example.test")])
    db.commit()
    return engine, db


@pytest.fixture()
def session():
    engine, db = _open()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _delete(db, user_id: int | None = 1) -> httpx.Response:
    app = FastAPI()
    app.include_router(account.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: db
    headers = {} if user_id is None else {"Authorization": f"Bearer {create_access_token({'sub': str(user_id)})}"}

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            return await client.delete(URL, headers=headers)

    return asyncio.run(go())


def _claim(user_id: int, comment: str, action: str, status: str = "approved") -> SpeakerClaim:
    return SpeakerClaim(
        public_comment_id=comment,
        comment_source="public_comment",
        user_id=user_id,
        requested_action=action,
        status=status,
        gist="what I said",
        display_name="Test Person",
        note="a note",
    )


def test_every_table_that_names_a_user_lets_the_account_go() -> None:
    fks = _user_fks()
    assert len(fks) >= 15
    kept = [f"{table.name}.{fk.parent.name}" for table, fk in fks if fk.ondelete not in ("CASCADE", "SET NULL")]
    assert kept == [], "add ondelete, or clear the rows in api/account_deletion.py"


def test_signed_out_is_401_and_deletes_nothing(session) -> None:
    assert _delete(session, None).status_code == 401
    assert session.query(User).count() == 2


def test_the_account_and_what_is_tied_to_it_are_gone(session) -> None:
    now = datetime.now(UTC)
    session.add_all(
        [
            UserPhone(user_id=1, phone_e164="+12055550100", consent_at=now, consent_version="v"),
            UserPhone(user_id=2, phone_e164="+12055550101", consent_at=now, consent_version="v"),
            SocialFollow(follower_id=1, target_type="topic", target_uid="housing"),
            SocialFollow(follower_id=2, target_type="user", target_id=1),
            SocialFollow(follower_id=2, target_type="topic", target_uid="housing"),
            ContactSubmission(sender_name="Test", sender_email=EMAIL.lower(), subject="Hi"),
            ContactSubmission(sender_name="Other", sender_email="reader-2@example.test", subject="Hi"),
        ]
        + [
            NewsletterSignup(
                email=email, jurisdiction_id="p", token_hash=email, consent_version="v", consented_at=now, confirm_sent_at=now
            )
            for email in (EMAIL.lower(), "reader-2@example.test")
        ]
    )
    session.commit()

    lines: list[str] = []
    sink = logger.add(lines.append, level="DEBUG")
    try:
        r = _delete(session)
    finally:
        logger.remove(sink)

    assert r.status_code == 204
    assert r.headers["cache-control"] == "no-store"
    session.expire_all()
    assert [u.user_id for u in session.query(User)] == [2]
    assert [p.user_id for p in session.query(UserPhone)] == [2]
    assert [(f.follower_id, f.target_type) for f in session.query(SocialFollow)] == [(2, "topic")]
    assert [s.email for s in session.query(NewsletterSignup)] == ["reader-2@example.test"]
    assert {s.sender_email for s in session.query(ContactSubmission)} == {None, "reader-2@example.test"}
    assert "reader-1" not in "".join(lines).lower()
    # The old sign-in no longer works.
    assert _delete(session).status_code == 401


def test_a_hidden_name_stays_hidden_after_the_account_is_gone(session) -> None:
    session.add_all(
        [
            _claim(1, "hidden", "hide"),
            _claim(1, "removed", "remove"),
            _claim(1, "asked", "hide", "pending"),
            _claim(1, "refused", "hide", "rejected"),
            _claim(1, "named", "claim"),
            _claim(2, "theirs", "hide"),
        ]
    )
    session.commit()
    assert _delete(session).status_code == 204
    session.expire_all()
    rows = {c.public_comment_id: c for c in session.query(SpeakerClaim)}
    assert set(rows) == {"hidden", "removed", "asked", "theirs"}
    for key in ("hidden", "removed", "asked"):
        c = rows[key]
        assert (c.user_id, c.display_name, c.gist, c.note) == (None, None, None, None)
    assert (rows["hidden"].requested_action, rows["hidden"].status) == ("hide", "approved")
    assert rows["asked"].status == "pending"
    assert (rows["theirs"].user_id, rows["theirs"].display_name) == (2, "Test Person")


def test_without_migration_132_nothing_is_deleted_and_no_name_comes_back() -> None:
    engine, db = _open(skip=("speaker_claim",))
    db.execute(
        text(
            "CREATE TABLE speaker_claim (speaker_claim_id INTEGER PRIMARY KEY, public_comment_id TEXT, comment_source TEXT, "
            'user_id INTEGER NOT NULL REFERENCES "user"(user_id) ON DELETE CASCADE, requested_action TEXT, status TEXT, '
            "confirms_meeting BOOLEAN, gist TEXT, display_name TEXT, note TEXT, reviewed_at TEXT, created_at TEXT, updated_at TEXT)"
        )
    )
    db.execute(
        text(
            "INSERT INTO speaker_claim (public_comment_id, comment_source, user_id, requested_action, status) "
            "VALUES ('hidden', 'public_comment', 1, 'hide', 'approved')"
        )
    )
    db.add(UserLocation(user_id=1, name="Testville", shared_level="jurisdiction", jurisdiction_id="p"))
    db.commit()
    r = _delete(db)
    assert r.status_code == 503
    assert "Nothing was changed" in r.json()["detail"]
    db.expire_all()
    assert db.query(User).count() == 2
    assert db.query(UserLocation).count() == 1
    assert db.execute(text("SELECT user_id FROM speaker_claim")).scalar() == 1
    # The other reader asked for nothing, so their account still goes.
    assert _delete(db, 2).status_code == 204
    db.close()
    engine.dispose()


def test_only_a_missing_table_is_skipped_never_a_missing_column() -> None:
    def failed(message: str, pgcode: str | None) -> ProgrammingError:
        orig = Exception(message)
        orig.pgcode = pgcode
        return ProgrammingError("", {}, orig)

    assert _missing_table(failed('relation "speaker_claim" does not exist', "42P01"))
    assert not _missing_table(failed('column "gist" of relation "speaker_claim" does not exist', "42703"))


def test_a_database_without_the_optional_tables_still_deletes() -> None:
    engine, db = _open(skip=("speaker_claim", "user_phone"))
    assert _delete(db).status_code == 204
    db.close()
    engine.dispose()
