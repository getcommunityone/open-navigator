"""#3578: GET and PUT /api/me/email-prefs (api/routes/email_prefs.py).

Offline: the rows live in an in-memory SQLite copy of ``user``, ``user_email_pref`` and ``email_unsubscribe_event`` (the
ORM models). The Postgres CHECKs are covered by tests/db/test_email_and_alerts_db.py.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import get_current_user
from api.database import get_db
from api.models import Base, EmailUnsubscribeEvent, User, UserEmailPref
from api.routes import email_prefs


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            UserEmailPref.__table__,
            EmailUnsubscribeEvent.__table__,
        ],
    )
    db = sessionmaker(bind=engine)()
    db.add_all(
        [
            User(user_id=1, email="reader-1@example.test"),
            User(user_id=2, email="reader-2@example.test"),
        ]
    )
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _app(db, user_id: int | None = 1) -> FastAPI:
    app = FastAPI()
    app.include_router(email_prefs.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = (
        (lambda: SimpleNamespace(user_id=user_id))
        if user_id is not None
        else (lambda: None)
    )
    return app


@asynccontextmanager
async def _client(app: FastAPI):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client


def _prefs(db) -> list[tuple]:
    db.expire_all()
    return [
        (p.user_id, p.alert_frequency, p.all_off_at is not None)
        for p in db.query(UserEmailPref).all()
    ]


def _events(db) -> list[tuple]:
    db.expire_all()
    return [
        (e.user_id, e.scope, e.target_uid, e.via)
        for e in db.query(EmailUnsubscribeEvent).all()
    ]


@pytest.mark.asyncio
async def test_signed_out_gets_401(session) -> None:
    async with _client(_app(session, user_id=None)) as client:
        got = await client.get("/api/me/email-prefs")
        put = await client.put("/api/me/email-prefs", json={"alert_frequency": "daily"})
    assert got.status_code == 401 and put.status_code == 401
    assert _prefs(session) == []


@pytest.mark.asyncio
async def test_the_defaults_are_weekly_and_on_and_reading_writes_nothing(
    session,
) -> None:
    async with _client(_app(session)) as client:
        r = await client.get("/api/me/email-prefs")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    assert r.json() == {"alert_frequency": "weekly", "all_off": False}
    assert _prefs(session) == []


@pytest.mark.asyncio
async def test_daily_alerts_are_stored_and_a_repeat_changes_nothing(session) -> None:
    async with _client(_app(session)) as client:
        first = await client.put(
            "/api/me/email-prefs", json={"alert_frequency": "daily"}
        )
        again = await client.put(
            "/api/me/email-prefs", json={"alert_frequency": "daily"}
        )
        got = await client.get("/api/me/email-prefs")
    assert first.headers["cache-control"] == "no-store"
    assert first.json() == {
        "alert_frequency": "daily",
        "all_off": False,
        "changed": True,
    }
    assert again.json()["changed"] is False
    assert got.json() == {"alert_frequency": "daily", "all_off": False}
    assert _prefs(session) == [(1, "daily", False)]
    assert _events(session) == []


@pytest.mark.asyncio
async def test_stop_all_email_is_recorded_once_and_can_be_undone(
    session, caplog
) -> None:
    handler = logger.add(caplog.handler, format="{message}", level="DEBUG")
    try:
        async with _client(_app(session)) as client:
            off = await client.put("/api/me/email-prefs", json={"all_off": True})
            off_again = await client.put("/api/me/email-prefs", json={"all_off": True})
            on = await client.put("/api/me/email-prefs", json={"all_off": False})
    finally:
        logger.remove(handler)
    assert off.json() == {"alert_frequency": "weekly", "all_off": True, "changed": True}
    assert off_again.json()["changed"] is False
    assert on.json() == {"alert_frequency": "weekly", "all_off": False, "changed": True}
    assert _events(session) == [(1, "all", None, "settings")]
    assert _prefs(session) == [(1, "weekly", False)]
    # Logs name the setting, never the reader or an address.
    assert "email prefs changed: alerts weekly, all email off" in caplog.text
    assert "@" not in caplog.text and "reader-1" not in caplog.text


@pytest.mark.asyncio
async def test_a_reader_changes_only_their_own_settings(session) -> None:
    async with _client(_app(session, user_id=2)) as client:
        await client.put(
            "/api/me/email-prefs", json={"alert_frequency": "daily", "all_off": True}
        )
    async with _client(_app(session, user_id=1)) as client:
        mine = await client.get("/api/me/email-prefs")
    assert mine.json() == {"alert_frequency": "weekly", "all_off": False}
    assert _prefs(session) == [(2, "daily", True)]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "body", [{}, {"alert_frequency": "hourly"}, {"all_off": "maybe"}]
)
async def test_a_bad_body_is_422(session, body) -> None:
    async with _client(_app(session)) as client:
        r = await client.put("/api/me/email-prefs", json=body)
    assert r.status_code == 422
    assert _prefs(session) == []


@pytest.mark.asyncio
async def test_alerts_on_the_website_only_is_a_choice_and_an_unknown_one_is_refused(
    session,
) -> None:
    """#4295: ``site`` keeps topic alerts on the website; a place's weekly email is a separate setting."""
    async with _client(_app(session)) as client:
        put = await client.put("/api/me/email-prefs", json={"alert_frequency": "site"})
        bad = await client.put(
            "/api/me/email-prefs", json={"alert_frequency": "hourly"}
        )
    assert put.json() == {"alert_frequency": "site", "all_off": False, "changed": True}
    assert bad.status_code == 422
    assert _prefs(session) == [(1, "site", False)]
