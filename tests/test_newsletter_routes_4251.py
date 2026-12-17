"""#4251: email-only sign-up for Our Town Weekly (api/routes/newsletter.py).

Offline: rows live in an in-memory SQLite copy of the ORM tables; the place lookup (``follows._labels``) is replaced
with one synthetic place; mail goes through the fake transport. No real email is sent. Addresses use the reserved
.test domain. The logs are captured to check that no address or token is written.
"""

from __future__ import annotations

import hashlib
import re
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from core_lib.email import EmailSettings, FakeTransport, send_confirmation
from fastapi import FastAPI
from loguru import logger
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.database import get_db
from api.models import (
    Base,
    EmailUnsubscribeEvent,
    NewsletterSignup,
    SocialFollow,
    User,
    UserEmailPref,
)
from api.routes import follows, newsletter

PLACE = "test_place_al"
OTHER = "test_other_al"
SERVED = {PLACE: "Testville", OTHER: "Otherton"}
ADDR = "Reader.One@Example.test"
SITE = "https://site.example.test"
GOOD = EmailSettings(
    transport="fake",
    postal_address="1 Test Street, Testville, AL 35000",
    token_secret="s" * 40,
    public_site_url=SITE,
)


@pytest.fixture()
def caplog(caplog):
    handler_id = logger.add(caplog.handler, format="{message}", level="DEBUG")
    yield caplog
    logger.remove(handler_id)


@pytest.fixture()
def db(monkeypatch):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def _fk_on(conn, _r):
        conn.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(
        engine,
        tables=[
            User.__table__,
            SocialFollow.__table__,
            UserEmailPref.__table__,
            EmailUnsubscribeEvent.__table__,
            NewsletterSignup.__table__,
        ],
    )
    monkeypatch.setattr(
        follows,
        "_labels",
        lambda _db, tt, ids: {i: SERVED[i] for i in ids if tt == "place" and i in SERVED},
    )
    newsletter.reset_limits()
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    engine.dispose()


class Mail:
    def __init__(self) -> None:
        self.transport = FakeTransport()
        self.settings = GOOD

    def __call__(self, message):
        return send_confirmation(
            message, settings=self.settings, transport=self.transport
        )

    @property
    def count(self) -> int:
        return len(self.transport.sent)

    def token(self, n: int = -1) -> str:
        body = self.transport.sent[n].get_body(("plain",)).get_content()
        return re.search(r"/newsletter/confirm\?token=([\w-]+)", body).group(1)


@pytest.fixture()
def mail():
    return Mail()


@asynccontextmanager
async def client(db, mail):
    app = FastAPI()
    app.include_router(newsletter.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[newsletter.get_email_settings] = lambda: mail.settings
    app.dependency_overrides[newsletter.get_confirmation_sender] = lambda: mail
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("203.0.113.9", 1234)),
        base_url="http://testserver",
    ) as c:
        yield c


def body(**kw):
    base = {
        "email": ADDR,
        "jurisdiction_id": PLACE,
        "consent_version": "2027-01",
        "website": "",
    }
    base.update(kw)
    return base


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _count(db, model) -> int:
    db.expire_all()
    return db.execute(select(func.count()).select_from(model)).scalar_one()


def _user(db, email: str = ADDR):
    db.expire_all()
    return db.execute(
        select(User).where(func.lower(User.email) == email.lower())
    ).scalar_one_or_none()


def _notify(db, uid: int, tt: str, target: str):
    db.expire_all()
    return db.execute(
        select(SocialFollow.notify).where(
            SocialFollow.follower_id == uid,
            SocialFollow.target_type == tt,
            SocialFollow.target_uid == target,
        )
    ).scalar_one_or_none()


# ----------------------------------------------------------------- status


@pytest.mark.asyncio
async def test_status_true_only_when_real_mail_can_go(db, mail):
    async with client(db, mail) as c:
        r = await c.get("/api/newsletter/status")
        assert r.json() == {"available": True}
        assert r.headers["cache-control"] == "no-store"
        for change in (
            {"transport": "console"},
            {"token_secret": "short"},
            {"public_site_url": ""},
            {"postal_address": ""},
            {"sender": ""},
        ):
            mail.settings = EmailSettings(**{**GOOD.__dict__, **change})
            assert (await c.get("/api/newsletter/status")).json() == {
                "available": False
            }


# -------------------------------------------------------------- subscribe


@pytest.mark.asyncio
async def test_subscribe_stores_a_hashed_pending_row_and_mails_once(db, mail):
    async with client(db, mail) as c:
        r = await c.post("/api/newsletter/subscribe", json=body())
    assert r.status_code == 202 and r.json() == {"status": "check_email"}
    assert r.headers["cache-control"] == "no-store"
    assert mail.count == 1
    sent = mail.transport.sent[0]
    assert sent["To"] == ADDR.lower() and "Testville" in sent["Subject"]
    assert sent["Subject"] == "Confirm Our Town Weekly · Testville"
    row = db.execute(select(NewsletterSignup)).scalar_one()
    assert row.email == ADDR.lower() and row.send_count == 1
    assert row.token_hash == _hash(mail.token()) and mail.token() not in row.token_hash
    assert _user(db) is None  # nothing but the pending row until the link is pressed


@pytest.mark.asyncio
async def test_malformed_input_is_422_unknown_place_404_unavailable_503(db, mail):
    async with client(db, mail) as c:
        for bad in (
            body(email="nope"),
            body(email="a@b"),
            body(consent_version=""),
            body(jurisdiction_id=""),
        ):
            assert (await c.post("/api/newsletter/subscribe", json=bad)).status_code == 422
        assert (
            await c.post("/api/newsletter/subscribe", json=body(jurisdiction_id="nowhere"))
        ).status_code == 404
        mail.settings = EmailSettings(**{**GOOD.__dict__, "transport": "console"})
        assert (await c.post("/api/newsletter/subscribe", json=body())).status_code == 503
    assert mail.count == 0 and _count(db, NewsletterSignup) == 0


@pytest.mark.asyncio
async def test_honeypot_answers_the_same_and_sends_nothing(db, mail):
    async with client(db, mail) as c:
        r = await c.post("/api/newsletter/subscribe", json=body(website="http://spam"))
    assert r.status_code == 202 and r.json() == {"status": "check_email"}
    assert mail.count == 0 and _count(db, NewsletterSignup) == 0


@pytest.mark.asyncio
async def test_same_answer_for_new_pending_account_and_subscribed(db, mail):
    db.add(User(user_id=5, email="member@example.test", is_verified=True, is_active=True))
    db.flush()
    db.add(SocialFollow(follower_id=5, target_type="place", target_uid=PLACE, notify=True))
    db.add(User(user_id=6, email="other@example.test", is_verified=True, is_active=True))
    db.commit()
    answers = []
    async with client(db, mail) as c:
        for addr in (ADDR, ADDR, "member@example.test", "other@example.test"):
            r = await c.post("/api/newsletter/subscribe", json=body(email=addr))
            answers.append((r.status_code, r.json(), r.headers["cache-control"]))
    assert len(set(map(str, answers))) == 1
    # new + (pending, too soon: none) + subscribed (none) + account not yet following (one)
    assert mail.count == 2
    assert [e[1] for e in mail.transport.envelopes] == [ADDR.lower(), "other@example.test"]


@pytest.mark.asyncio
async def test_deactivated_account_gets_no_mail(db, mail):
    db.add(User(user_id=7, email=ADDR.lower(), is_verified=True, is_active=False))
    db.commit()
    async with client(db, mail) as c:
        r = await c.post("/api/newsletter/subscribe", json=body())
    assert r.status_code == 202 and mail.count == 0


@pytest.mark.asyncio
async def test_resend_needs_ten_minutes_and_stops_at_three(db, mail):
    async with client(db, mail) as c:
        for _ in range(2):
            assert (await c.post("/api/newsletter/subscribe", json=body())).status_code == 202
        assert mail.count == 1  # second one was under 10 minutes
        for n in (2, 3, 4):
            row = db.execute(select(NewsletterSignup)).scalar_one()
            row.confirm_sent_at = datetime.now(UTC) - timedelta(minutes=11)
            db.commit()
            assert (await c.post("/api/newsletter/subscribe", json=body())).status_code == 202
            assert mail.count == min(n, 3)
    row = db.execute(select(NewsletterSignup)).scalar_one()
    assert row.send_count == 3 and _count(db, NewsletterSignup) == 1
    # each resend made a new token; the old one no longer works
    assert len({_hash(mail.token(i)) for i in range(3)}) == 3


@pytest.mark.asyncio
async def test_expired_pending_rows_are_deleted_on_subscribe(db, mail):
    db.add(
        NewsletterSignup(
            email="old@example.test",
            jurisdiction_id=PLACE,
            token_hash="h" * 64,
            consent_version="v",
            consented_at=datetime.now(UTC) - timedelta(days=9),
            confirm_sent_at=datetime.now(UTC) - timedelta(days=8),
        )
    )
    db.commit()
    async with client(db, mail) as c:
        await c.post("/api/newsletter/subscribe", json=body())
    emails = [r.email for r in db.execute(select(NewsletterSignup)).scalars()]
    assert emails == [ADDR.lower()]


@pytest.mark.asyncio
async def test_limits_per_ip_per_address_and_overall(db, mail, monkeypatch):
    monkeypatch.setattr(newsletter, "PER_IP", newsletter.Rule.parse("t-ip0", "100/hour burst 100"))
    async with client(db, mail) as c:
        codes = [
            (await c.post("/api/newsletter/subscribe", json=body())).status_code
            for _ in range(7)
        ]
    assert codes[:6] == [202] * 6 and codes[-1] == 429  # per address
    newsletter.reset_limits()
    monkeypatch.setattr(newsletter, "PER_IP", newsletter.Rule.parse("t-ip", "2/hour burst 2"))
    async with client(db, mail) as c:
        codes = [
            (await c.post("/api/newsletter/subscribe", json=body(email=f"u{i}@example.test"))).status_code
            for i in range(3)
        ]
        r = await c.post("/api/newsletter/subscribe", json=body(email="u9@example.test"))
    assert codes == [202, 202, 429]
    assert int(r.headers["retry-after"]) >= 1 and r.headers["cache-control"] == "no-store"
    newsletter.reset_limits()
    monkeypatch.setattr(newsletter, "PER_IP", newsletter.Rule.parse("t-ip2", "100/hour burst 100"))
    monkeypatch.setattr(newsletter, "EVERYONE", newsletter.Rule.parse("t-all", "2/hour burst 2"))
    async with client(db, mail) as c:
        codes = [
            (await c.post("/api/newsletter/subscribe", json=body(email=f"v{i}@example.test"))).status_code
            for i in range(3)
        ]
    assert codes == [202, 202, 429]


@pytest.mark.asyncio
async def test_no_address_or_token_in_logs(db, mail, caplog):
    async with client(db, mail) as c:
        await c.post("/api/newsletter/subscribe", json=body())
        tok = mail.token()
        await c.post("/api/newsletter/confirm", json={"token": tok})
    text = caplog.text
    assert "example.test" not in text and tok not in text and PLACE not in text


# ---------------------------------------------------------------- confirm


async def _signup(c, mail, **kw) -> str:
    await c.post("/api/newsletter/subscribe", json=body(**kw))
    return mail.token()


@pytest.mark.asyncio
async def test_confirm_makes_the_account_and_turns_on_only_that_place(db, mail):
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        r = await c.post("/api/newsletter/confirm", json={"token": tok})
        again = await c.post("/api/newsletter/confirm", json={"token": tok})
    assert r.status_code == 200
    assert r.json() == {"status": "subscribed", "jurisdiction_id": PLACE, "name": "Testville"}
    assert r.headers["cache-control"] == "no-store"
    assert "access_token" not in r.text and "set-cookie" not in r.headers
    u = _user(db)
    assert u.email == ADDR.lower() and u.is_verified and u.is_active
    assert u.oauth_provider is None and u.oauth_id is None
    assert _notify(db, u.user_id, "place", PLACE) is True
    assert _count(db, SocialFollow) == 1 and _count(db, NewsletterSignup) == 0
    assert again.status_code == 410


@pytest.mark.asyncio
async def test_a_get_confirms_nothing(db, mail):
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        r = await c.get(f"/api/newsletter/confirm?token={tok}")
    assert r.status_code == 405
    assert _count(db, NewsletterSignup) == 1 and _user(db) is None


@pytest.mark.asyncio
async def test_unknown_and_expired_tokens_are_410(db, mail):
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        row = db.execute(select(NewsletterSignup)).scalar_one()
        row.confirm_sent_at = datetime.now(UTC) - timedelta(days=7, minutes=1)
        db.commit()
        assert (await c.post("/api/newsletter/confirm", json={"token": tok})).status_code == 410
        assert (await c.post("/api/newsletter/confirm", json={"token": "nope"})).status_code == 410
    assert _user(db) is None


@pytest.mark.asyncio
async def test_existing_account_is_found_not_duplicated_and_nothing_revealed(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), full_name="Real Name", is_verified=True, is_active=True))
    db.flush()
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=OTHER, notify=True))
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=PLACE, notify=False))
    db.commit()
    async with client(db, mail) as c:
        tok = await _signup(c, mail, email=ADDR.upper())
        r = await c.post("/api/newsletter/confirm", json={"token": tok})
    assert r.json() == {"status": "subscribed", "jurisdiction_id": PLACE, "name": "Testville"}
    assert "Real Name" not in r.text and "user_id" not in r.text
    assert _count(db, User) == 1
    assert _notify(db, 3, "place", PLACE) is True
    assert _notify(db, 3, "place", OTHER) is True  # not stopped: they were already mailing


@pytest.mark.asyncio
async def test_already_following_answers_already(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), is_verified=True, is_active=True))
    db.flush()
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=PLACE, notify=True))
    db.commit()
    db.add(
        NewsletterSignup(
            email=ADDR.lower(), jurisdiction_id=PLACE, token_hash=_hash("t" * 40),
            consent_version="v", consented_at=datetime.now(UTC), confirm_sent_at=datetime.now(UTC),
        )
    )
    db.commit()
    async with client(db, mail) as c:
        r = await c.post("/api/newsletter/confirm", json={"token": "t" * 40})
    assert r.json()["status"] == "already" and _count(db, SocialFollow) == 1
    assert _count(db, NewsletterSignup) == 0


@pytest.mark.asyncio
async def test_stop_all_is_cleared_but_other_places_and_topics_stay_off(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), is_verified=True, is_active=True))
    db.flush()
    db.add(UserEmailPref(user_id=3, all_off_at=datetime.now(UTC)))
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=OTHER, notify=True))
    db.add(SocialFollow(follower_id=3, target_type="topic", target_uid="data-centers", notify=True))
    db.add(SocialFollow(follower_id=3, target_type="leader", target_uid="p1"))
    db.commit()
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        r = await c.post("/api/newsletter/confirm", json={"token": tok})
    assert r.json()["status"] == "subscribed"
    db.expire_all()
    assert db.get(UserEmailPref, 3).all_off_at is None
    assert _notify(db, 3, "place", PLACE) is True
    assert _notify(db, 3, "place", OTHER) is False
    assert _notify(db, 3, "topic", "data-centers") is False
    assert _count(db, EmailUnsubscribeEvent) == 2


@pytest.mark.asyncio
async def test_deactivated_account_is_never_reactivated(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), is_verified=True, is_active=False))
    db.add(
        NewsletterSignup(
            email=ADDR.lower(), jurisdiction_id=PLACE, token_hash=_hash("d" * 40),
            consent_version="v", consented_at=datetime.now(UTC), confirm_sent_at=datetime.now(UTC),
        )
    )
    db.commit()
    async with client(db, mail) as c:
        r = await c.post("/api/newsletter/confirm", json={"token": "d" * 40})
    assert r.status_code == 410
    db.expire_all()
    assert db.get(User, 3).is_active is False and _count(db, SocialFollow) == 0
    assert _count(db, NewsletterSignup) == 0


@pytest.mark.asyncio
async def test_a_second_signup_after_confirming_makes_no_second_row_or_mail(db, mail):
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        await c.post("/api/newsletter/confirm", json={"token": tok})
        sent = mail.count
        r = await c.post("/api/newsletter/subscribe", json=body())
    assert r.status_code == 202 and mail.count == sent
    assert _count(db, SocialFollow) == 1 and _count(db, NewsletterSignup) == 0


# ------------------------------------------------- the weekly send picks it up


def _readers(db, user_id=None):
    """The weekly job's own reader query (``weekly_email.READERS_SQL``), run on SQLite: only the $1 placeholder differs."""
    from core_lib.notify import weekly_email
    from sqlalchemy import text

    sql = weekly_email.READERS_SQL.replace("$1::integer", ":u").replace("$1", ":u")
    return [
        tuple(r) for r in db.execute(text(sql), {"u": user_id}).all()
    ]


@pytest.mark.asyncio
async def test_a_confirmed_signup_is_picked_up_by_the_weekly_send(db, mail):
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        assert _readers(db) == []  # pending: nobody is mailed
        await c.post("/api/newsletter/confirm", json={"token": tok})
    uid = _user(db).user_id
    assert _readers(db) == [(uid, PLACE)]
    assert _readers(db, uid) == [(uid, PLACE)]


@pytest.mark.asyncio
async def test_stop_all_then_confirm_mails_only_the_confirmed_place(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), is_verified=True, is_active=True))
    db.flush()
    db.add(UserEmailPref(user_id=3, all_off_at=datetime.now(UTC)))
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=OTHER, notify=True))
    db.commit()
    assert _readers(db) == []
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        await c.post("/api/newsletter/confirm", json={"token": tok})
    assert _readers(db) == [(3, PLACE)]


@pytest.mark.asyncio
async def test_a_reader_who_stopped_all_email_can_sign_up_for_the_same_place_again(db, mail):
    db.add(User(user_id=3, email=ADDR.lower(), is_verified=True, is_active=True))
    db.flush()
    db.add(UserEmailPref(user_id=3, all_off_at=datetime.now(UTC)))
    db.add(SocialFollow(follower_id=3, target_type="place", target_uid=PLACE, notify=True))
    db.commit()
    async with client(db, mail) as c:
        tok = await _signup(c, mail)
        r = await c.post("/api/newsletter/confirm", json={"token": tok})
    assert r.status_code == 200 and r.json()["status"] == "subscribed"
    db.expire_all()
    assert db.get(UserEmailPref, 3).all_off_at is None


@pytest.mark.asyncio
async def test_the_switch_turns_the_sign_up_off(db, mail, monkeypatch):
    monkeypatch.setenv("NEWSLETTER_EMAIL_SIGNUP", "off")
    async with client(db, mail) as c:
        assert (await c.get("/api/newsletter/status")).json() == {"available": False}
