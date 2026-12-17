"""#3783: POST /api/webhooks/twilio/incoming (api/routes/twilio_incoming.py).

Requests are signed in the test with Twilio's algorithm (``core_lib.sms.compute_signature``) and a test token; rows live
in an in-memory SQLite ``user`` / ``user_phone``. Nothing reaches Twilio.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from core_lib.sms import TextSettings, compute_signature
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.models import Base, User, UserPhone
from api.routes import twilio_incoming as ti

TOKEN = "test-auth-token"
URL = "https://example.test/api/webhooks/twilio/incoming"
PHONE = "+12055550100"
OTHER = "+12055550199"


@pytest.fixture()
def db():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine, tables=[User.__table__, UserPhone.__table__])
    session = sessionmaker(bind=engine)()
    now = datetime.now(UTC)
    session.add_all(
        [
            User(user_id=1, email="r1@example.test"),
            User(user_id=2, email="r2@example.test"),
        ]
    )
    session.add_all(
        [
            UserPhone(
                user_id=1,
                phone_e164=PHONE,
                consent_at=now,
                consent_version="2027-01",
                confirmed_at=now,
            ),
            UserPhone(
                user_id=2,
                phone_e164=OTHER,
                consent_at=now,
                consent_version="2027-01",
                confirmed_at=now,
            ),
        ]
    )
    session.commit()
    yield session
    session.close()
    engine.dispose()


def _app(db, token: str = TOKEN, webhook_url: str | None = URL) -> FastAPI:
    app = FastAPI()
    app.include_router(ti.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[ti.get_text_settings] = lambda: TextSettings(
        auth_token=token
    )
    app.dependency_overrides[ti.get_webhook_url] = lambda: webhook_url
    return app


def _post(
    app: FastAPI,
    fields: dict,
    *,
    signature: str | None = "sign",
    headers: dict | None = None,
) -> httpx.Response:
    hdrs = dict(headers or {})
    if signature == "sign":
        hdrs["X-Twilio-Signature"] = compute_signature(TOKEN, URL, fields)
    elif signature is not None:
        hdrs["X-Twilio-Signature"] = signature

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://example.test"
        ) as c:
            return await c.post(
                "/api/webhooks/twilio/incoming", data=fields, headers=hdrs
            )

    return asyncio.run(go())


def _phones(db) -> set[str]:
    db.expire_all()
    return {p.phone_e164 for p in db.query(UserPhone).all()}


def _msg(fields: dict) -> dict:
    return {
        "MessageSid": "SMtest0001",
        "AccountSid": "ACtest",
        "To": "+12055559999",
        **fields,
    }


@pytest.mark.parametrize("signature", [None, "", "not-the-signature"])
def test_unsigned_or_wrongly_signed_is_refused(db, signature) -> None:
    res = _post(_app(db), _msg({"From": PHONE, "Body": "STOP"}), signature=signature)
    assert res.status_code == 403
    assert _phones(db) == {PHONE, OTHER}


def test_no_token_configured_refuses_everything(db) -> None:
    res = _post(_app(db, token=""), _msg({"From": PHONE, "Body": "STOP"}))
    assert res.status_code == 403
    assert _phones(db) == {PHONE, OTHER}


def test_signature_over_a_different_body_is_refused(db) -> None:
    signed = _msg({"From": PHONE, "Body": "HELLO"})
    sent = _msg({"From": PHONE, "Body": "STOP"})
    res = _post(_app(db), sent, signature=compute_signature(TOKEN, URL, signed))
    assert res.status_code == 403
    assert _phones(db) == {PHONE, OTHER}


@pytest.mark.parametrize(
    "body",
    [
        "STOP",
        "stop",
        " Stop. ",
        "UNSUBSCRIBE",
        "cancel",
        "end",
        "quit",
        "stop all",
        "STOPALL",
    ],
)
def test_stop_deletes_only_that_number(db, body) -> None:
    res = _post(_app(db), _msg({"From": PHONE, "Body": body}))
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/xml")
    assert res.text.endswith("<Response></Response>")
    assert _phones(db) == {OTHER}


def test_opt_out_type_stop_deletes(db) -> None:
    res = _post(
        _app(db), _msg({"From": PHONE, "Body": "please no more", "OptOutType": "STOP"})
    )
    assert res.status_code == 200
    assert _phones(db) == {OTHER}


def test_stop_from_an_unknown_number_is_fine(db) -> None:
    res = _post(_app(db), _msg({"From": "+12055550142", "Body": "STOP"}))
    assert res.status_code == 200
    assert _phones(db) == {PHONE, OTHER}


def test_help_answers_who_we_are_and_how_to_stop(db) -> None:
    res = _post(_app(db), _msg({"From": PHONE, "Body": "help"}))
    assert res.status_code == 200
    assert (
        "<Message>" in res.text and "CommunityOne Navigator" in res.text and "STOP" in res.text
    )
    assert _phones(db) == {PHONE, OTHER}


def test_start_does_not_turn_texts_back_on(db) -> None:
    _post(_app(db), _msg({"From": PHONE, "Body": "STOP"}))
    res = _post(_app(db), _msg({"From": PHONE, "Body": "START"}))
    assert res.status_code == 200
    assert "Settings" in res.text
    assert _phones(db) == {OTHER}


def test_other_text_gets_no_reply_and_changes_nothing(db) -> None:
    res = _post(
        _app(db), _msg({"From": PHONE, "Body": "Thanks! See you at the meeting"})
    )
    assert res.text.endswith("<Response></Response>")
    assert _phones(db) == {PHONE, OTHER}


def test_signed_url_falls_back_to_the_proxied_address(db) -> None:
    fields = _msg({"From": PHONE, "Body": "STOP"})
    proxied = "https://public.example.test/api/webhooks/twilio/incoming"
    sig = compute_signature(TOKEN, proxied, fields)
    res = _post(
        _app(db, webhook_url=None),
        fields,
        signature=sig,
        headers={"X-Forwarded-Proto": "https", "Host": "public.example.test"},
    )
    assert res.status_code == 200
    assert _phones(db) == {OTHER}


def test_keyword() -> None:
    assert ti.keyword("STOP") == "stop"
    assert ti.keyword("stop please") == "other"
    assert ti.keyword("Info") == "help"
    assert ti.keyword("") == "other"


def test_no_number_or_body_in_logs(db) -> None:
    lines: list[str] = []
    sink = logger.add(lambda m: lines.append(str(m)), level="DEBUG")
    try:
        _post(_app(db), _msg({"From": PHONE, "Body": "My secret words"}))
        _post(_app(db), _msg({"From": PHONE, "Body": "HELP"}))
        _post(_app(db), _msg({"From": PHONE, "Body": "STOP"}))
        _post(_app(db), _msg({"From": OTHER, "Body": "STOP"}), signature="bad")
    finally:
        logger.remove(sink)
    joined = "\n".join(lines)
    assert lines
    for secret in (PHONE, OTHER, "2055550100", "My secret words"):
        assert secret not in joined
