"""#3539: get_current_user writes last_login at most once a day; sign-in still stamps it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import create_access_token, get_current_user, should_refresh_last_login
from api.models import Base, User
from api.routes.auth import get_or_create_user


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.updates = []  # type: ignore[attr-defined]

    @event.listens_for(engine, "before_cursor_execute")
    def _count_updates(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith("UPDATE"):
            session.updates.append(statement)  # type: ignore[attr-defined]

    try:
        yield session
    finally:
        session.close()


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _user(db, last_login: datetime | None) -> User:
    user = User(
        email="a@example.com",
        oauth_provider="google",
        oauth_id="g1",
        last_login=last_login,
    )
    db.add(user)
    db.commit()
    db.updates.clear()
    return user


def _creds(user: User) -> HTTPAuthorizationCredentials:
    token = create_access_token({"sub": str(user.user_id)})
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_recent_last_login_is_not_rewritten(db) -> None:
    stamp = _now() - timedelta(hours=1)
    user = _user(db, stamp)
    got = get_current_user(_creds(user), db)
    assert got.user_id == user.user_id
    assert db.updates == []
    db.refresh(user)
    assert user.last_login == stamp


def test_day_old_last_login_is_refreshed(db) -> None:
    stamp = _now() - timedelta(hours=25)
    user = _user(db, stamp)
    get_current_user(_creds(user), db)
    db.refresh(user)
    assert user.last_login > stamp
    assert len(db.updates) == 1


def test_missing_last_login_is_written(db) -> None:
    user = _user(db, None)
    get_current_user(_creds(user), db)
    db.refresh(user)
    assert user.last_login is not None


def test_sign_in_still_stamps_last_login(db) -> None:
    stamp = _now() - timedelta(minutes=5)
    user = _user(db, stamp)
    again = get_or_create_user(
        db, email="a@example.com", provider="google", oauth_id="g1", email_verified=True
    )
    assert again.user_id == user.user_id
    assert again.last_login > stamp


@pytest.mark.parametrize(
    "age,expected",
    [
        (timedelta(hours=23, minutes=59), False),
        (timedelta(hours=24), True),
        (timedelta(days=3), True),
    ],
)
def test_should_refresh_boundary(age: timedelta, expected: bool) -> None:
    now = datetime(2026, 12, 14, 12, 0, 0)
    assert should_refresh_last_login(now - age, now) is expected
    assert should_refresh_last_login(None, now) is True


def test_aware_values_compare_in_utc() -> None:
    now = datetime(2026, 12, 14, 12, 0, 0)
    aware = datetime(2026, 12, 14, 11, 0, 0, tzinfo=UTC)
    assert should_refresh_last_login(aware, now) is False
