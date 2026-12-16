"""#3783: GET, PUT, DELETE /api/me/phone and POST /api/me/phone/confirm (api/routes/phone.py).

Offline: the rows live in an in-memory SQLite copy of ``user``, ``user_phone`` and ``text_send`` (the ORM models), with
foreign keys on so the account-deletion cascade is real. Codes go through the fake transport; nothing is texted. The
logs are captured to check that no number or code is written.
"""

from __future__ import annotations

import re
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import httpx
import pytest
from core_lib.sms import (
    FakeTransport,
    OutgoingText,
    code_text,
    normalize_us_phone,
    send,
)
from core_lib.sms.confirm import code_hash, new_code
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.auth import get_current_user
from api.database import get_db
from api.models import Base, TextSend, User, UserPhone
from api.routes import phone

PHONE = "+12055550100"
TYPED = "(205) 555-0100"
SECRET = "test-secret"


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _record):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(
        engine, tables=[User.__table__, UserPhone.__table__, TextSend.__table__]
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


class Sender:
    """The fake transport behind ``core_lib.sms.send``; ``fail`` makes the next deliveries fail."""

    def __init__(self) -> None:
        self.transport = FakeTransport()
        self.fail = False

    def __call__(self, message: OutgoingText):
        if self.fail:
            self.transport.fail_with = OSError("down")
        return send(message, transport=self.transport)

    @property
    def codes(self) -> list[str]:
        return [re.search(r"\b(\d{6})\b", t.body).group(1) for t in self.transport.sent]


@pytest.fixture()
def sender():
    return Sender()


def _app(db, sender, user_id: int | None = 1) -> FastAPI:
    app = FastAPI()
    app.include_router(phone.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[phone.get_text_sender] = lambda: sender
    app.dependency_overrides[phone.get_code_secret] = lambda: SECRET
    app.dependency_overrides[phone.get_texts_available] = lambda: False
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


def _row(db, user_id: int = 1) -> UserPhone | None:
    db.expire_all()
    return db.get(UserPhone, user_id)


BODY = {"phone": TYPED, "consent_version": "2027-01"}


# ---------------------------------------------------------------- the helpers in core_lib.sms.confirm


@pytest.mark.parametrize(
    "typed",
    [
        "(205) 555-0100",
        "205-555-0100",
        "205.555.0100",
        "2055550100",
        "1 205 555 0100",
        "+1 205 555 0100",
        PHONE,
    ],
)
def test_us_numbers_normalize_to_e164(typed: str) -> None:
    assert normalize_us_phone(typed) == PHONE


@pytest.mark.parametrize(
    "typed",
    [
        "",
        "   ",
        "555-0100",
        "+44 20 7946 0958",
        "205555010",
        "20555501000",
        "(105) 555-0100",
        "(205) 155-0100",
        "205-555-01OO",
        "205+555-0100",
        "++12055550100",
    ],
)
def test_other_numbers_are_refused(typed: str) -> None:
    assert normalize_us_phone(typed) is None


def test_code_is_six_digits_and_its_hash_is_bound_to_reader_and_number() -> None:
    code = new_code()
    assert re.fullmatch(r"\d{6}", code)
    h = code_hash(SECRET, 1, PHONE, code)
    assert h != code_hash(SECRET, 2, PHONE, code)
    assert h != code_hash(SECRET, 1, "+12055550101", code)
    assert h != code_hash("other", 1, PHONE, code)
    assert code not in h


def test_code_text_says_how_to_stop() -> None:
    assert "STOP" in code_text("123456")
    OutgoingText(to=PHONE, body=code_text("123456"))  # passes the sending rules


# ---------------------------------------------------------------- routes


@pytest.mark.asyncio
async def test_sign_in_required(session, sender) -> None:
    async with _client(_app(session, sender, user_id=None)) as client:
        assert (await client.get("/api/me/phone")).status_code == 401
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 401
        assert (
            await client.post("/api/me/phone/confirm", json={"code": "123456"})
        ).status_code == 401
        assert (await client.delete("/api/me/phone")).status_code == 401
    assert sender.transport.sent == []


@pytest.mark.asyncio
async def test_no_phone_by_default(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        res = await client.get("/api/me/phone")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    assert res.json() == {"has_phone": False, "confirmed": False, "last_digits": None, "can_text": False}
    assert _row(session) is None


@pytest.mark.asyncio
async def test_put_stores_unconfirmed_and_texts_a_code_then_confirm(
    session, sender
) -> None:
    async with _client(_app(session, sender)) as client:
        res = await client.put("/api/me/phone", json=BODY)
        assert res.status_code == 202
        assert res.headers["cache-control"] == "no-store"
        assert res.json() == {
            "confirmed": False,
            "code_sent": True,
            "expires_in_minutes": 10,
        }
        row = _row(session)
        assert row.phone_e164 == PHONE
        assert row.consent_version == "2027-01"
        assert row.consent_at is not None
        assert row.confirmed_at is None
        [message] = sender.transport.sent
        assert message.to == PHONE
        [code] = sender.codes
        assert code not in (row.confirm_code_hash or "")  # only the hash is stored

        state = (await client.get("/api/me/phone")).json()
        assert state == {"has_phone": True, "confirmed": False, "last_digits": "00", "can_text": False}

        res = await client.post("/api/me/phone/confirm", json={"code": code})
        assert res.status_code == 200
        assert res.headers["cache-control"] == "no-store"
        assert res.json() == {"confirmed": True}
    row = _row(session)
    assert row.confirmed_at is not None
    assert (
        row.confirm_code_hash,
        row.confirm_code_expires_at,
        row.confirm_attempts,
    ) == (None, None, 0)


@pytest.mark.asyncio
async def test_invalid_number_and_consent_are_refused(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        assert (
            await client.put(
                "/api/me/phone", json={**BODY, "phone": "+44 20 7946 0958"}
            )
        ).status_code == 422
        assert (
            await client.put("/api/me/phone", json={"phone": TYPED})
        ).status_code == 422
        assert (
            await client.put("/api/me/phone", json={**BODY, "consent_version": "v 1;"})
        ).status_code == 422
    assert _row(session) is None
    assert sender.transport.sent == []


@pytest.mark.asyncio
async def test_wrong_code_counts_down_then_the_code_is_spent(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        await client.put("/api/me/phone", json=BODY)
        [code] = sender.codes
        wrong = "000000" if code != "000000" else "111111"
        lefts = []
        for _ in range(5):
            res = await client.post("/api/me/phone/confirm", json={"code": wrong})
            assert res.status_code == 400
            lefts.append(res.json()["attempts_left"])
        assert lefts == [4, 3, 2, 1, 0]
        # Even the right code no longer works.
        res = await client.post("/api/me/phone/confirm", json={"code": code})
        assert res.status_code == 410
    assert _row(session).confirmed_at is None


@pytest.mark.asyncio
async def test_expired_code_is_refused(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        await client.put("/api/me/phone", json=BODY)
        [code] = sender.codes
        row = _row(session)
        row.confirm_code_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
        res = await client.post("/api/me/phone/confirm", json={"code": code})
    assert res.status_code == 410
    assert _row(session).confirmed_at is None


@pytest.mark.asyncio
async def test_confirm_without_a_number_is_404(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        res = await client.post("/api/me/phone/confirm", json={"code": "123456"})
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_new_code_at_most_once_a_minute(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 202
        res = await client.put("/api/me/phone", json=BODY)
        assert res.status_code == 429
        assert int(res.headers["retry-after"]) >= 1
        row = _row(session)
        row.confirm_code_sent_at = datetime.now(UTC) - timedelta(minutes=2)
        session.commit()
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 202
        first, second = sender.codes
        # The first code no longer confirms.
        if first != second:
            assert (
                await client.post("/api/me/phone/confirm", json={"code": first})
            ).status_code == 400
        assert (
            await client.post("/api/me/phone/confirm", json={"code": second})
        ).status_code == 200
    assert len(sender.transport.sent) == 2


@pytest.mark.asyncio
async def test_confirmed_same_number_texts_nothing(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        await client.put("/api/me/phone", json=BODY)
        await client.post("/api/me/phone/confirm", json={"code": sender.codes[0]})
        res = await client.put("/api/me/phone", json=BODY)
    assert res.status_code == 200
    assert res.json() == {
        "confirmed": True,
        "code_sent": False,
        "expires_in_minutes": None,
    }
    assert len(sender.transport.sent) == 1


@pytest.mark.asyncio
async def test_new_number_must_be_confirmed_again(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        await client.put("/api/me/phone", json=BODY)
        await client.post("/api/me/phone/confirm", json={"code": sender.codes[0]})
        res = await client.put("/api/me/phone", json={**BODY, "phone": "205-555-0199"})
    assert res.status_code == 202
    row = _row(session)
    assert row.phone_e164 == "+12055550199"
    assert row.confirmed_at is None


@pytest.mark.asyncio
async def test_number_of_another_reader_is_409(session, sender) -> None:
    async with _client(_app(session, sender, user_id=2)) as client:
        await client.put("/api/me/phone", json=BODY)
    async with _client(_app(session, sender, user_id=1)) as client:
        res = await client.put("/api/me/phone", json=BODY)
    assert res.status_code == 409
    assert _row(session, 1) is None
    assert len(sender.transport.sent) == 1


@pytest.mark.asyncio
async def test_send_failure_is_502_and_can_retry_at_once(session, sender) -> None:
    sender.fail = True
    async with _client(_app(session, sender)) as client:
        res = await client.put("/api/me/phone", json=BODY)
        assert res.status_code == 502
        assert _row(session).confirm_code_sent_at is None
        sender.fail = False
        sender.transport.fail_with = None
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 202


@pytest.mark.asyncio
async def test_delete_removes_the_number_at_once(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        await client.put("/api/me/phone", json=BODY)
        res = await client.delete("/api/me/phone")
        assert res.status_code == 204
        assert res.headers["cache-control"] == "no-store"
        assert _row(session) is None
        # Deleting again is fine.
        assert (await client.delete("/api/me/phone")).status_code == 204


def test_deleting_the_account_deletes_the_number_and_texts(session) -> None:
    session.add(
        UserPhone(
            user_id=1,
            phone_e164=PHONE,
            consent_at=datetime.now(UTC),
            consent_version="2027-01",
        )
    )
    session.add(
        TextSend(user_id=1, period_key=date(2027, 1, 5), status="sent", segments=1)
    )
    session.commit()
    session.execute(text('DELETE FROM "user" WHERE user_id = 1'))
    session.commit()
    session.expire_all()
    assert session.query(UserPhone).count() == 0
    assert session.query(TextSend).count() == 0


def test_text_send_has_no_number_column() -> None:
    assert not {c.name for c in TextSend.__table__.columns} & {
        "phone",
        "phone_e164",
        "to",
        "body",
    }


@pytest.mark.asyncio
async def test_no_number_or_code_in_logs(session, sender) -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        async with _client(_app(session, sender)) as client:
            await client.put("/api/me/phone", json=BODY)
            code = sender.codes[0]
            await client.post(
                "/api/me/phone/confirm",
                json={"code": "000000" if code != "000000" else "111111"},
            )
            await client.post("/api/me/phone/confirm", json={"code": code})
            await client.delete("/api/me/phone")
    finally:
        logger.remove(sink)
    joined = "\n".join(lines)
    assert lines, "expected the routes to log their outcomes"
    for secret in (PHONE, "2055550100", "555-0100", code):
        assert secret not in joined


@pytest.mark.asyncio
async def test_switching_numbers_does_not_skip_the_minute(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 202
        res = await client.put("/api/me/phone", json={**BODY, "phone": "205-555-0199"})
    assert res.status_code == 429
    assert len(sender.transport.sent) == 1
    assert _row(session).phone_e164 == PHONE


@pytest.mark.asyncio
async def test_at_most_five_codes_a_day_to_any_numbers(session, sender) -> None:
    async with _client(_app(session, sender)) as client:
        statuses = []
        for i in range(6):
            res = await client.put(
                "/api/me/phone", json={**BODY, "phone": f"205-555-01{10 + i}"}
            )
            statuses.append(res.status_code)
            row = _row(session)
            row.confirm_code_sent_at = datetime.now(UTC) - timedelta(minutes=2)
            session.commit()
    assert statuses == [202, 202, 202, 202, 202, 429]
    assert len(sender.transport.sent) == 5
    # A new day starts a new count.
    row = _row(session)
    row.codes_sent_on = datetime.now(UTC).date() - timedelta(days=1)
    session.commit()
    async with _client(_app(session, sender)) as client:
        assert (await client.put("/api/me/phone", json=BODY)).status_code == 202


# ---------------------------------------------------------------- can_text (Settings offers texts only when they can arrive)


@pytest.mark.parametrize(
    ("env", "expected"),
    [({}, False), ({"TEXT_TRANSPORT": "console"}, False), ({"TEXT_TRANSPORT": "fake"}, False),
     ({"TEXT_TRANSPORT": "twilio"}, True), ({"TEXT_TRANSPORT": "carrier-pigeon"}, False)],
)
def test_texts_are_available_only_with_twilio(monkeypatch, env, expected) -> None:
    monkeypatch.delenv("TEXT_TRANSPORT", raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert phone.get_texts_available() is expected


@pytest.mark.asyncio
async def test_get_phone_says_when_texts_can_be_sent(session, sender) -> None:
    app = _app(session, sender)
    app.dependency_overrides[phone.get_texts_available] = lambda: True
    async with _client(app) as client:
        res = await client.get("/api/me/phone")
    assert res.status_code == 200
    assert res.json()["can_text"] is True
