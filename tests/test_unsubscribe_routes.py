"""#3576: unsubscribe with a signed link (api/routes/unsubscribe.py), and no token in logs or spans.

Offline: the rows live in an in-memory SQLite copy of the ORM tables, and the place-name lookup (``follows._labels``,
which reads the jurisdictions mart) is replaced with synthetic targets. The Postgres constraints, the migration and
the account-deletion cascade are covered by tests/db/test_email_and_alerts_db.py. No email is sent.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
import pytest
from core_lib.email import make_token
from core_lib.redact import RedactingLogFilter
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.models import Base, EmailUnsubscribeEvent, SocialFollow, User, UserEmailPref
from api.routes import follows, unsubscribe
from api.telemetry import redact_request_span

SECRET = "test-secret-" + "q" * 32
SERVED = {
    "place": {"test_place_al": "Testville"},
    "topic": {"data-centers": "Data centers"},
}
INVALID = "This link isn't valid; sign in to change your email settings"


@pytest.fixture()
def caplog(caplog):
    handler_id = logger.add(caplog.handler, format="{message}", level="DEBUG")
    yield caplog
    logger.remove(handler_id)


@pytest.fixture()
def session(monkeypatch):
    monkeypatch.setenv("EMAIL_TOKEN_SECRET", SECRET)
    monkeypatch.delenv("EMAIL_TRANSPORT", raising=False)
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            SocialFollow.__table__,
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
    db.flush()
    db.add_all(
        [
            SocialFollow(
                follower_id=1,
                target_type="place",
                target_uid="test_place_al",
                notify=True,
            ),
            SocialFollow(
                follower_id=1,
                target_type="topic",
                target_uid="data-centers",
                notify=True,
            ),
            SocialFollow(
                follower_id=2,
                target_type="place",
                target_uid="test_place_al",
                notify=True,
            ),
        ]
    )
    db.commit()

    def fake_labels(_db, target_type, ids):
        return {i: SERVED[target_type][i] for i in ids if i in SERVED[target_type]}

    monkeypatch.setattr(follows, "_labels", fake_labels)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def _app(db) -> FastAPI:
    app = FastAPI()
    app.include_router(unsubscribe.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    return app


@asynccontextmanager
async def _client(app: FastAPI):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client


def _notify(db, user_id: int, target_type: str, target_uid: str) -> bool:
    db.expire_all()
    return (
        db.query(SocialFollow.notify)
        .filter_by(follower_id=user_id, target_type=target_type, target_uid=target_uid)
        .scalar()
    )


def _events(db) -> list[tuple]:
    db.expire_all()
    return [
        (e.user_id, e.scope, e.target_uid, e.via)
        for e in db.query(EmailUnsubscribeEvent).order_by(
            EmailUnsubscribeEvent.email_unsubscribe_event_id
        )
    ]


@pytest.mark.asyncio
async def test_get_describes_what_it_would_stop_and_changes_nothing(session) -> None:
    place = make_token(1, "place", "test_place_al", secret=SECRET)
    topic = make_token(1, "topic", "data-centers", secret=SECRET)
    everything = make_token(1, "all", None, secret=SECRET)
    async with _client(_app(session)) as client:
        r_place = await client.get("/api/unsubscribe", params={"token": place})
        r_topic = await client.get("/api/unsubscribe", params={"token": topic})
        r_all = await client.get("/api/unsubscribe", params={"token": everything})
    assert r_place.status_code == 200 and r_place.headers["cache-control"] == "no-store"
    assert r_place.json() == {
        "scope": "place",
        "target_id": "test_place_al",
        "label": "Testville",
        "what": "Our Town Weekly for Testville",
        "stopped": False,
    }
    assert r_topic.json()["what"] == "alerts for Data centers"
    assert r_all.json() == {
        "scope": "all",
        "target_id": None,
        "label": None,
        "what": "all email from CommunityOne Navigator",
        "stopped": False,
    }
    assert _notify(session, 1, "place", "test_place_al") is True
    assert _events(session) == []


@pytest.mark.asyncio
async def test_post_from_the_page_stops_that_place_only_and_records_it(session) -> None:
    token = make_token(1, "place", "test_place_al", secret=SECRET)
    async with _client(_app(session)) as client:
        r = await client.post("/api/unsubscribe", json={"token": token})
        after = await client.get("/api/unsubscribe", params={"token": token})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert (
        r.json()["stopped"] is True
        and r.json()["what"] == "Our Town Weekly for Testville"
    )
    assert _notify(session, 1, "place", "test_place_al") is False
    assert (
        _notify(session, 1, "topic", "data-centers") is True
    )  # the reader's other follow
    assert (
        _notify(session, 2, "place", "test_place_al") is True
    )  # another reader's follow of the same place
    assert _events(session) == [(1, "place", "test_place_al", "link")]
    assert after.json()["stopped"] is True


@pytest.mark.asyncio
async def test_one_click_body_stops_all_email_via_one_click(session) -> None:
    token = make_token(1, "all", None, secret=SECRET)
    async with _client(_app(session)) as client:
        r = await client.post(
            "/api/unsubscribe",
            params={"token": token},
            content=b"List-Unsubscribe=One-Click",
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    session.expire_all()
    assert session.get(UserEmailPref, 1).all_off_at is not None
    assert session.get(UserEmailPref, 2) is None
    assert _events(session) == [(1, "all", None, "one_click")]


@pytest.mark.asyncio
async def test_one_click_as_multipart_and_topic_scope(session) -> None:
    token = make_token(1, "topic", "data-centers", secret=SECRET)
    async with _client(_app(session)) as client:
        r = await client.post(
            "/api/unsubscribe",
            params={"token": token},
            files={"List-Unsubscribe": (None, "One-Click")},
        )
    assert r.status_code == 200
    assert _notify(session, 1, "topic", "data-centers") is False
    assert _events(session) == [(1, "topic", "data-centers", "one_click")]


@pytest.mark.asyncio
async def test_stopping_twice_records_once_and_scope_all_reads_as_stopped(
    session,
) -> None:
    everything = make_token(1, "all", None, secret=SECRET)
    place = make_token(1, "place", "test_place_al", secret=SECRET)
    async with _client(_app(session)) as client:
        first = await client.post("/api/unsubscribe", json={"token": everything})
        again = await client.post("/api/unsubscribe", params={"token": everything})
        place_after_all = await client.get("/api/unsubscribe", params={"token": place})
    assert first.status_code == again.status_code == 200
    assert _events(session) == [(1, "all", None, "link")]
    # Stop all email covers every place and topic, even with their own switch still on.
    assert place_after_all.json()["stopped"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get", "post"])
async def test_a_bad_or_altered_token_is_400_with_the_plain_message(
    session, method
) -> None:
    good = make_token(1, "all", None, secret=SECRET)
    altered = good[:-3] + ("AAA" if not good.endswith("AAA") else "BBB")
    other_key = make_token(1, "all", None, secret="another-secret-" + "w" * 32)
    async with _client(_app(session)) as client:
        for token in (altered, other_key, "not-a-token", ""):
            r = await getattr(client, method)(
                "/api/unsubscribe", params={"token": token}
            )
            assert r.status_code == 400, token
            assert r.json() == {"detail": INVALID}
            assert r.headers["cache-control"] == "no-store"
        missing = await getattr(client, method)("/api/unsubscribe")
        assert missing.status_code == 400
    session.expire_all()
    assert session.get(UserEmailPref, 1) is None
    assert _events(session) == []


@pytest.mark.asyncio
async def test_without_a_secret_every_link_is_refused_with_503(
    session, monkeypatch
) -> None:
    token = make_token(1, "all", None, secret=SECRET)
    monkeypatch.delenv("EMAIL_TOKEN_SECRET")
    async with _client(_app(session)) as client:
        r = await client.get("/api/unsubscribe", params={"token": token})
    assert r.status_code == 503 and r.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_a_deleted_account_reads_as_stopped_and_records_nothing(session) -> None:
    token = make_token(99, "all", None, secret=SECRET)
    async with _client(_app(session)) as client:
        got = await client.get("/api/unsubscribe", params={"token": token})
        posted = await client.post("/api/unsubscribe", params={"token": token})
    assert got.json()["stopped"] is True and posted.status_code == 200
    assert _events(session) == []


@pytest.mark.asyncio
async def test_logs_hold_no_address_no_token_and_no_user_id(session, caplog) -> None:
    tokens = [
        make_token(1, "place", "test_place_al", secret=SECRET),
        make_token(1, "all", None, secret=SECRET),
    ]
    async with _client(_app(session)) as client:
        for token in tokens:
            await client.get("/api/unsubscribe", params={"token": token})
            await client.post(
                "/api/unsubscribe",
                params={"token": token},
                content=b"List-Unsubscribe=One-Click",
                headers={"content-type": "application/x-www-form-urlencoded"},
            )
        await client.get("/api/unsubscribe", params={"token": "tampered.token"})
    assert "unsubscribe: place via one_click (stopped)" in caplog.text
    assert "unsubscribe: link not valid" in caplog.text
    assert "@" not in caplog.text
    for token in tokens:
        assert token not in caplog.text
    assert "test_place_al" not in caplog.text


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["get", "post"])
async def test_a_database_error_is_503_and_logs_no_ids(
    session, caplog, monkeypatch, method
) -> None:
    from sqlalchemy.exc import OperationalError

    def broken(*_args, **_kwargs):
        raise OperationalError(
            "SELECT ...",
            {"follower_id_1": 1, "target_uid_1": "test_place_al"},
            Exception("gone"),
        )

    monkeypatch.setattr(unsubscribe, "_user_exists", broken)
    token = make_token(1, "place", "test_place_al", secret=SECRET)
    async with _client(_app(session)) as client:
        r = await getattr(client, method)("/api/unsubscribe", params={"token": token})
    assert r.status_code == 503 and r.headers["cache-control"] == "no-store"
    assert "unsubscribe: database error OperationalError" in caplog.text
    assert "test_place_al" not in caplog.text and "follower_id" not in caplog.text
    assert token not in caplog.text


def test_the_access_log_filter_blanks_the_token() -> None:
    token = make_token(1, "all", None, secret=SECRET)
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        ("127.0.0.1:5000", "POST", f"/api/unsubscribe?token={token}", "1.1", 200),
        None,
    )
    assert RedactingLogFilter().filter(record) is True
    line = record.getMessage()
    assert (
        token not in line
        and "/api/unsubscribe?token=***" in line
        and line.endswith("200")
    )


def test_the_request_span_hook_blanks_the_token() -> None:
    token = make_token(1, "all", None, secret=SECRET)

    class FakeSpan:
        def __init__(self):
            self.attributes = {
                "http.url": f"http://testserver/api/unsubscribe?token={token}",
                "http.target": "/api/unsubscribe",
                "url.query": f"token={token}",
            }

        def is_recording(self):
            return True

        def set_attribute(self, key, value):
            self.attributes[key] = value

    span = FakeSpan()
    redact_request_span(span, {"query_string": f"token={token}".encode()})
    assert all(token not in v for v in span.attributes.values())
    assert span.attributes["http.target"] == "/api/unsubscribe"
    assert span.attributes["url.query"] == "token=***"


def test_the_request_span_hook_blanks_a_typed_address() -> None:
    """#4258: the geocoder takes a reader's address as q=, so its query never reaches a span; a search keeps its q."""

    class FakeSpan:
        def __init__(self, path: str, query: str):
            self.attributes = {"http.url": f"http://testserver{path}?{query}", "url.query": query}

        def is_recording(self):
            return True

        def set_attribute(self, key, value):
            self.attributes[key] = value

    query = "q=100+Example+St&limit=5"
    typed = FakeSpan("/api/geocode/search", query)
    redact_request_span(typed, {"path": "/api/geocode/search", "query_string": query.encode()})
    assert all("Example" not in v for v in typed.attributes.values())

    search = FakeSpan("/api/search", "q=zoning")
    redact_request_span(search, {"path": "/api/search", "query_string": b"q=zoning"})
    assert search.attributes["url.query"] == "q=zoning"

    zip_lookup = FakeSpan("/api/lookup/zip/35401", "")
    zip_lookup.attributes["url.path"] = "/api/lookup/zip/35401"
    redact_request_span(zip_lookup, {"path": "/api/lookup/zip/35401", "query_string": b""})
    assert all("35401" not in v for v in zip_lookup.attributes.values())
