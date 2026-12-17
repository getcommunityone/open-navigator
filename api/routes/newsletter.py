"""Our Town Weekly with only an email address, no account (#4251).

Routes (prefix ``/api/newsletter``), public, every answer ``Cache-Control: no-store``:

* ``GET /status`` answers ``{available}``: true only when real email can go (transport is not ``console``, and
  ``EMAIL_TOKEN_SECRET``, ``PUBLIC_SITE_URL``, ``EMAIL_FROM`` and ``EMAIL_POSTAL_ADDRESS`` are set). The page shows the
  address box only then; otherwise it keeps the follow button.
* ``POST /subscribe`` with ``{email, jurisdiction_id, consent_version, website}`` always answers 202
  ``{"status": "check_email"}``: the same whether the address has an account, is subscribed, is pending, or the
  honeypot ``website`` is filled (that one sends nothing). 422 only for malformed input, 404 for a place the site
  doesn't serve, 503 when real email can't be sent, 429 with ``Retry-After`` over a limit (per IP, per address, and
  overall per hour; each counts every well-formed request, so a 429 says nothing about the address). The email goes
  after the response (a background task) so timing stays close. An already-subscribed address gets no mail; a pending
  one gets a new link at most 3 times in all and at least 10 minutes apart. Pending rows not confirmed in 7 days are
  deleted on every call.
* ``POST /confirm`` with ``{token}`` is the double opt-in, in one transaction: unknown or older than 7 days is 410;
  otherwise it finds the account by email (case-insensitive) or makes one (verified, active, no OAuth provider, so a
  later sign-in with the same email links to it), turns that one place's weekly email on and deletes the pending row.
  When the reader had stopped all email, that is cleared, and their other places and topics are turned off so nothing
  else starts mailing again. A deactivated account is never reactivated (410). It signs nobody in and returns no
  account data. A GET never confirms (the route accepts POST only), so a mail scanner opening the link changes nothing.

Only the SHA-256 of the token is stored. Logs and spans hold outcomes only: never the address, the token, or the place
with the address. Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` (Decision 4).
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from core_lib.email import (
    ConfirmationEmail,
    EmailConfigError,
    EmailSettings,
    SendResult,
    send_confirmation,
)
from core_lib.http.ratelimit import (
    RateLimitConfig,
    RateLimiter,
    Rule,
    resolve_client_ip,
)
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import (
    EmailUnsubscribeEvent,
    NewsletterSignup,
    SocialFollow,
    User,
    UserEmailPref,
)
from api.routes import follows

router = APIRouter(prefix="/newsletter", tags=["newsletter"])
tracer = trace.get_tracer(__name__)

NO_STORE = {"Cache-Control": "no-store"}
TOKEN_TTL = timedelta(days=7)
RESEND_AFTER = timedelta(minutes=10)
MAX_SENDS = 3
_EMAIL = re.compile(r"^[^@\s<>\"',;:()]+@[^@\s<>\"',;:()]+\.[^@\s<>\"',;:()]+$")

# Per process, like the other public write routes. One reader sends one or two requests; a script sends many.
PER_IP = Rule.parse("newsletter-ip", "10/hour burst 5")
PER_ADDRESS = Rule.parse("newsletter-address", "6/hour burst 6")
EVERYONE = Rule.parse("newsletter-everyone", "300/hour burst 300")
_limiter = RateLimiter(RateLimitConfig())

ConfirmationSender = Callable[[ConfirmationEmail], SendResult]


def reset_limits() -> None:
    """Forget every counted request (tests)."""
    global _limiter
    _limiter = RateLimiter(RateLimitConfig())


def get_email_settings() -> EmailSettings:
    return EmailSettings.from_env()


def get_confirmation_sender() -> ConfirmationSender:
    """``send_confirmation`` with the environment's transport; tests override it with the fake transport."""
    return send_confirmation


def can_send(settings: EmailSettings) -> bool:
    """True when this server can send real confirmation email and the sign-up isn't switched off
    (``NEWSLETTER_EMAIL_SIGNUP=off``, which leaves every other email and its stop links working)."""
    if os.getenv("NEWSLETTER_EMAIL_SIGNUP", "on").strip().lower() == "off":
        return False
    if settings.transport == "console":
        return False
    try:
        settings.require_token_secret()
        settings.require_public_site_url()
    except EmailConfigError:
        return False
    return bool(
        settings.sender_address
        and settings.reply_to_header
        and settings.postal_address
    )


class NewsletterSubscribeIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    jurisdiction_id: str = Field(min_length=1, max_length=200)
    consent_version: str = Field(
        min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$"
    )
    # The honeypot: a hidden field a person never fills.
    website: str = Field("", max_length=500)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL.match(value):
            raise ValueError("not an email address")
        return value


class NewsletterConfirmIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class NewsletterStatus(BaseModel):
    available: bool


class NewsletterAccepted(BaseModel):
    status: str = "check_email"


class NewsletterConfirmed(BaseModel):
    status: str
    jurisdiction_id: str
    name: str


def _json(status: int, content: dict, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status, content=content, headers={**NO_STORE, **(headers or {})}
    )


def _accepted() -> JSONResponse:
    return _json(202, {"status": "check_email"})


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _aware(value: datetime | None) -> datetime | None:
    # SQLite hands back naive datetimes; Postgres timestamptz is aware. Both are UTC here.
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)


def _find_user(db: Session, email: str) -> User | None:
    return db.execute(
        select(User).where(func.lower(User.email) == email).limit(1)
    ).scalar_one_or_none()


def _stopped_all(db: Session, user_id: int) -> bool:
    pref = db.get(UserEmailPref, user_id)
    return pref is not None and pref.all_off_at is not None


def _over_limit(request: Request, email: str) -> JSONResponse | None:
    ip = getattr(request.state, "client_ip", None) or resolve_client_ip(
        request.scope, _limiter.config.trusted_proxies
    )
    key = hashlib.sha256(email.encode("utf-8")).hexdigest()[:24]
    for who, rule in ((ip, PER_IP), (key, PER_ADDRESS), ("all", EVERYONE)):
        allowed, _, wait = _limiter.hit(who, rule)
        if not allowed:
            if rule is EVERYONE:
                logger.warning("newsletter: confirmation emails are over the hourly cap")
            return _json(
                429,
                {"detail": "Too many requests. Try again later."},
                {"Retry-After": str(int(wait) + 1)},
            )
    return None


def _send_in_background(
    sender: ConfirmationSender, message: ConfirmationEmail
) -> None:
    try:
        result = sender(message)
    except Exception as exc:  # noqa: BLE001 - a refused or misconfigured message must not surface; class name only
        logger.error("newsletter: confirmation not built ({})", type(exc).__name__)
        return
    if not result.ok:
        logger.warning("newsletter: confirmation not sent ({})", result.error)


@router.get("/status", response_model=NewsletterStatus)
async def status(settings: EmailSettings = Depends(get_email_settings)):
    """Whether this server can send real email, so the page knows to show the address box."""
    return _json(200, {"available": can_send(settings)})


@router.post("/subscribe", status_code=202, response_model=NewsletterAccepted)
async def subscribe(
    body: NewsletterSubscribeIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: EmailSettings = Depends(get_email_settings),
    sender: ConfirmationSender = Depends(get_confirmation_sender),
):
    """Start a sign-up: store a pending row and mail one confirmation link. Same answer in every case."""
    if body.website.strip():
        # A bot. Same answer, nothing stored, nothing sent.
        return _accepted()
    if not can_send(settings):
        return _json(503, {"detail": "Email sign-up isn't available right now."})
    limited = _over_limit(request, body.email)
    if limited is not None:
        return limited
    with tracer.start_as_current_span("newsletter.subscribe") as span:
        now = datetime.now(UTC)
        token: str | None = None
        try:
            db.query(NewsletterSignup).filter(
                NewsletterSignup.confirm_sent_at < now - TOKEN_TTL
            ).delete(synchronize_session=False)
            names = follows._labels(db, "place", [body.jurisdiction_id])
            if body.jurisdiction_id not in names:
                db.commit()
                span.set_attribute("newsletter.outcome", "unknown_place")
                return _json(404, {"detail": "No place found for that id"})
            place_name = names[body.jurisdiction_id]
            user = _find_user(db, body.email)
            skip = user is not None and (
                user.is_active is False
                or (
                    follows._notify_on(
                        db, user.user_id, "place", body.jurisdiction_id
                    )
                    # A reader who stopped all email gets nothing now, so signing up again must work.
                    and not _stopped_all(db, user.user_id)
                )
            )
            if not skip:
                row = db.execute(
                    select(NewsletterSignup).where(
                        NewsletterSignup.email == body.email,
                        NewsletterSignup.jurisdiction_id == body.jurisdiction_id,
                    )
                ).scalar_one_or_none()
                fresh = secrets.token_urlsafe(32)
                if row is None:
                    db.add(
                        NewsletterSignup(
                            email=body.email,
                            jurisdiction_id=body.jurisdiction_id,
                            token_hash=_hash(fresh),
                            consent_version=body.consent_version,
                            consented_at=now,
                            confirm_sent_at=now,
                            send_count=1,
                        )
                    )
                    token = fresh
                elif row.send_count < MAX_SENDS and now - _aware(
                    row.confirm_sent_at
                ) >= RESEND_AFTER:
                    row.token_hash = _hash(fresh)
                    row.confirm_sent_at = now
                    row.send_count = row.send_count + 1
                    token = fresh
            db.commit()
        except IntegrityError:
            # A second request for the same address and place raced this one; the first one holds the row.
            db.rollback()
            span.set_attribute("newsletter.outcome", "raced")
            return _accepted()
        except SQLAlchemyError as exc:
            db.rollback()
            logger.error("newsletter: database error {}", type(exc).__name__)
            return _json(503, {"detail": "Please try again in a minute."})
        span.set_attribute("newsletter.outcome", "queued" if token else "no_mail")
    if token is not None:
        link = f"{settings.public_site_url.rstrip('/')}/newsletter/confirm?token={token}"
        message = ConfirmationEmail(
            to=body.email,
            subject=f"Confirm Our Town Weekly · {place_name}",
            confirm_url=link,
            place_name=place_name,
        )
        background.add_task(_send_in_background, sender, message)
    return _accepted()


def _gone() -> JSONResponse:
    return _json(410, {"detail": "This link has expired or was already used."})


@router.post("/confirm", response_model=NewsletterConfirmed)
async def confirm(body: NewsletterConfirmIn, db: Session = Depends(get_db)):
    """Press-the-link step: make or find the account and turn that one place's weekly email on."""
    with tracer.start_as_current_span("newsletter.confirm") as span:
        now = datetime.now(UTC)
        try:
            row = db.execute(
                select(NewsletterSignup).where(
                    NewsletterSignup.token_hash == _hash(body.token.strip())
                )
            ).scalar_one_or_none()
            if row is None:
                span.set_attribute("newsletter.outcome", "unknown")
                return _gone()
            if _aware(row.confirm_sent_at) < now - TOKEN_TTL:
                db.delete(row)
                db.commit()
                span.set_attribute("newsletter.outcome", "expired")
                return _gone()
            email, place = row.email, row.jurisdiction_id
            user = _find_user(db, email)
            if user is not None and user.is_active is False:
                db.delete(row)
                db.commit()
                span.set_attribute("newsletter.outcome", "deactivated")
                return _gone()
            if user is None:
                user = User(
                    email=email, is_verified=True, is_active=True, is_admin=False
                )
                db.add(user)
                db.flush()
            uid = user.user_id
            cleared = False
            pref = db.get(UserEmailPref, uid)
            if pref is not None and pref.all_off_at is not None:
                pref.all_off_at = None
                pref.updated_at = now
                cleared = True
                # They had stopped everything: only this place comes back on.
                for other in (
                    db.query(SocialFollow)
                    .filter(
                        SocialFollow.follower_id == uid,
                        SocialFollow.target_type.in_(("place", "topic")),
                        SocialFollow.notify.is_(True),
                        ~(
                            (SocialFollow.target_type == "place")
                            & (SocialFollow.target_uid == place)
                        ),
                    )
                    .all()
                ):
                    other.notify = False
                    other.notify_changed_at = now
                    db.add(
                        EmailUnsubscribeEvent(
                            user_id=uid,
                            scope=other.target_type,
                            target_uid=other.target_uid,
                            via="settings",
                            created_at=now,
                        )
                    )
            follow = (
                db.query(SocialFollow)
                .filter(
                    SocialFollow.follower_id == uid,
                    SocialFollow.target_type == "place",
                    SocialFollow.target_uid == place,
                )
                .first()
            )
            was_on = bool(follow is not None and follow.notify)
            if follow is None:
                follow = SocialFollow(
                    follower_id=uid, target_type="place", target_uid=place
                )
                db.add(follow)
            if not was_on:
                follow.notify = True
                follow.notify_changed_at = now
            db.delete(row)
            names = follows._labels(db, "place", [place])
            db.commit()
        except IntegrityError:
            db.rollback()
            span.set_attribute("newsletter.outcome", "raced")
            return _gone()
        except SQLAlchemyError as exc:
            db.rollback()
            logger.error("newsletter: database error {}", type(exc).__name__)
            return _json(503, {"detail": "Please try again in a minute."})
        status_word = "already" if was_on and not cleared else "subscribed"
        span.set_attribute("newsletter.outcome", status_word)
    logger.info("newsletter: confirmed ({})", status_word)
    return _json(
        200,
        {
            "status": status_word,
            "jurisdiction_id": place,
            "name": names.get(place, place),
        },
    )
