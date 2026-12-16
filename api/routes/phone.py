"""A signed-in reader's number for text alerts (#3783): give it, confirm it with a texted code, or delete it.

Routes (prefix ``/api/me``), sign-in required (401 without it), every answer ``Cache-Control: no-store``:

* ``GET /api/me/phone`` answers ``{has_phone, confirmed, last_digits, can_text}``. ``last_digits`` is the last two digits
  only, so Settings can say "texts go to the number ending 00" without sending the number back. ``can_text`` is true
  only when ``TEXT_TRANSPORT`` is ``twilio``, so Settings offers texts only where a code can actually arrive. Reading
  never writes.
* ``PUT /api/me/phone`` with ``{phone, consent_version}`` stores the number unconfirmed, with when and to which wording
  the reader agreed, and texts a 6-digit code (202, ``{confirmed: false, code_sent: true, expires_in_minutes}``).
  US numbers only (422 otherwise). The same number, already confirmed, answers 200 and texts nothing. A new code goes
  at most once a minute and 5 times a UTC day per account, whatever the number (429 with ``Retry-After``). A number another reader has is 409. A new
  number replaces the old one and must be confirmed again. If the text can't be sent the answer is 502.
* ``POST /api/me/phone/confirm`` with ``{code}`` sets ``confirmed_at`` when the code matches (200 ``{confirmed:
  true}``). A wrong code is 400 with ``attempts_left``; after 5 wrong tries, or 10 minutes, the code is spent (410:
  ask for a new one). No number on file is 404.
* ``DELETE /api/me/phone`` deletes the row at once (204), the same as replying STOP. Texts stop and the number is gone.

The code is never stored, only its HMAC (``core_lib.sms.code_hash``, keyed with the API's signing secret and bound to
the reader and the number). Logs and spans carry the outcome only: never the user, the number, the code or a text's
body (AGENTS.md "Our users' data"). Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts").
No alert is sent by this module; the daily job (``python -m core_lib.notify.text_alerts``) is a later slice of #3783.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from core_lib.sms import (
    CODE_TTL_MINUTES,
    MAX_CODES_PER_DAY,
    MAX_CONFIRM_ATTEMPTS,
    RESEND_AFTER_SECONDS,
    OutgoingText,
    SendResult,
    TextConfigError,
    TextSettings,
    code_hash,
    code_text,
    codes_match,
    new_code,
    normalize_us_phone,
    send,
)
from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.auth import SECRET_KEY, require_auth
from api.database import get_db
from api.models import User, UserPhone

router = APIRouter(prefix="/me", tags=["text alerts"])
tracer = trace.get_tracer(__name__)

NO_STORE = "no-store"
TextSender = Callable[[OutgoingText], SendResult]


def get_text_sender() -> TextSender:
    """The function that texts the code: ``core_lib.sms.send`` with the environment's transport (``console`` unless
    ``TEXT_TRANSPORT`` says otherwise). Tests override it with the fake transport."""
    return send


def get_texts_available() -> bool:
    """True when this API can really text (``TEXT_TRANSPORT=twilio``). With ``console`` (the default) a code is only
    logged, so Settings must not ask a reader to wait for one. A bad setting counts as unavailable."""
    try:
        return TextSettings.from_env().transport == "twilio"
    except TextConfigError:
        return False


def get_code_secret() -> str:
    return SECRET_KEY


class PhoneState(BaseModel):
    has_phone: bool = False
    confirmed: bool = False
    last_digits: str | None = None
    can_text: bool = Field(False, description="True only when the API can really send a text (TEXT_TRANSPORT=twilio).")


class PhoneIn(BaseModel):
    phone: str = Field(min_length=1, max_length=32)
    # The version of the consent wording the reader saw (Settings sends it), e.g. "2027-01".
    consent_version: str = Field(
        min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$"
    )


class PhoneSet(BaseModel):
    confirmed: bool
    code_sent: bool
    expires_in_minutes: int | None = None


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=16)


class Confirmed(BaseModel):
    confirmed: bool


def _json(status: int, content: dict, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content=content,
        headers={"Cache-Control": NO_STORE, **(headers or {})},
    )


def _aware(value: datetime | None) -> datetime | None:
    # SQLite hands back naive datetimes; Postgres timestamptz is aware. Both are UTC here.
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)


def _seconds_to_midnight(now: datetime) -> int:
    midnight = datetime.combine(
        now.date() + timedelta(days=1), datetime.min.time(), tzinfo=UTC
    )
    return max(int((midnight - now).total_seconds()), 1)


def _unavailable(db: Session, exc: SQLAlchemyError) -> JSONResponse:
    db.rollback()
    # The class name only: the error's text can quote the number or the user id.
    logger.error("phone: database error {}", type(exc).__name__)
    return _json(500, {"detail": "Failed to change your text settings"})


def _clear_code(row: UserPhone) -> None:
    row.confirm_code_hash = None
    row.confirm_code_expires_at = None
    row.confirm_code_sent_at = None
    row.confirm_attempts = 0


@router.get("/phone", response_model=PhoneState)
async def get_phone(
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
    can_text: bool = Depends(get_texts_available),
):
    """Whether the reader has a number on file, whether it is confirmed, its last two digits, and whether texts can be
    sent at all."""
    response.headers["Cache-Control"] = NO_STORE
    try:
        row = db.get(UserPhone, current_user.user_id)
    except SQLAlchemyError as exc:
        return _unavailable(db, exc)
    if row is None:
        return PhoneState(can_text=can_text)
    return PhoneState(
        has_phone=True,
        confirmed=row.confirmed_at is not None,
        last_digits=row.phone_e164[-2:],
        can_text=can_text,
    )


@router.put("/phone", response_model=PhoneSet, status_code=202)
async def put_phone(
    body: PhoneIn,
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
    sender: TextSender = Depends(get_text_sender),
    secret: str = Depends(get_code_secret),
):
    """Store the number unconfirmed and text a code to confirm it."""
    response.headers["Cache-Control"] = NO_STORE
    phone = normalize_us_phone(body.phone)
    if phone is None:
        return _json(
            422, {"detail": "Enter a US mobile number, for example (205) 555-0100"}
        )
    user_id = current_user.user_id
    with tracer.start_as_current_span("phone.put") as span:
        now = datetime.now(UTC)
        try:
            row = db.get(UserPhone, user_id)
            if (
                row is not None
                and row.phone_e164 == phone
                and row.confirmed_at is not None
            ):
                span.set_attribute("phone.outcome", "already_confirmed")
                return _json(
                    200, PhoneSet(confirmed=True, code_sent=False).model_dump()
                )
            # Per account, whatever the number: switching numbers must not get round the limits, or one account
            # could text many people who never asked.
            sent_at = _aware(row.confirm_code_sent_at) if row is not None else None
            if sent_at is not None and now - sent_at < timedelta(
                seconds=RESEND_AFTER_SECONDS
            ):
                wait = RESEND_AFTER_SECONDS - int((now - sent_at).total_seconds())
                span.set_attribute("phone.outcome", "too_soon")
                return _json(
                    429,
                    {
                        "detail": "A code was just sent. Wait a minute before asking for another."
                    },
                    {"Retry-After": str(max(wait, 1))},
                )
            today = now.date()
            sent_today = (
                row.codes_sent_count or 0
                if row is not None and row.codes_sent_on == today
                else 0
            )
            if sent_today >= MAX_CODES_PER_DAY:
                span.set_attribute("phone.outcome", "daily_limit")
                return _json(
                    429,
                    {"detail": "Too many codes today. Try again tomorrow."},
                    {"Retry-After": str(_seconds_to_midnight(now))},
                )
            other = db.execute(
                select(UserPhone.user_id).where(
                    UserPhone.phone_e164 == phone, UserPhone.user_id != user_id
                )
            ).first()
            if other is not None:
                span.set_attribute("phone.outcome", "in_use")
                return _json(
                    409, {"detail": "That number is already used by another account."}
                )
            code = new_code()
            if row is None:
                row = UserPhone(user_id=user_id, confirm_attempts=0)
                db.add(row)
            row.phone_e164 = phone
            row.consent_at = now
            row.consent_version = body.consent_version
            row.confirmed_at = None
            row.confirm_code_hash = code_hash(secret, user_id, phone, code)
            row.confirm_code_expires_at = now + timedelta(minutes=CODE_TTL_MINUTES)
            row.confirm_code_sent_at = now
            row.confirm_attempts = 0
            row.codes_sent_on = today
            row.codes_sent_count = sent_today + 1
            db.commit()
        except IntegrityError:
            # Another reader saved the same number between our check and the commit.
            db.rollback()
            span.set_attribute("phone.outcome", "in_use")
            return _json(
                409, {"detail": "That number is already used by another account."}
            )
        except SQLAlchemyError as exc:
            return _unavailable(db, exc)

        try:
            result = sender(OutgoingText(to=phone, body=code_text(code)))
        except TextConfigError as exc:
            logger.error("phone: text settings error {}", type(exc).__name__)
            result = SendResult(
                ok=False, transport="", segments=0, error=type(exc).__name__
            )
        if not result.ok:
            # Let the reader ask again at once rather than wait out the minute.
            try:
                row.confirm_code_sent_at = None
                row.codes_sent_count = max((row.codes_sent_count or 1) - 1, 0)
                db.commit()
            except SQLAlchemyError as exc:
                return _unavailable(db, exc)
            span.set_attribute("phone.outcome", "send_failed")
            logger.warning("phone: confirm code not sent ({})", result.error)
            return _json(
                502, {"detail": "We couldn't send the code. Try again in a minute."}
            )
        span.set_attribute("phone.outcome", "code_sent")
    logger.info("phone: confirm code sent via {}", result.transport)
    return PhoneSet(
        confirmed=False, code_sent=True, expires_in_minutes=CODE_TTL_MINUTES
    )


@router.post("/phone/confirm", response_model=Confirmed)
async def confirm_phone(
    body: CodeIn,
    response: Response,
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
    secret: str = Depends(get_code_secret),
):
    """Confirm the number with the code we texted."""
    response.headers["Cache-Control"] = NO_STORE
    code = "".join(body.code.split())
    with tracer.start_as_current_span("phone.confirm") as span:
        try:
            row = db.get(UserPhone, current_user.user_id)
            if row is None:
                span.set_attribute("phone.outcome", "no_phone")
                return _json(404, {"detail": "No number on file. Add one first."})
            if row.confirmed_at is not None:
                span.set_attribute("phone.outcome", "already_confirmed")
                return Confirmed(confirmed=True)
            now = datetime.now(UTC)
            expires = _aware(row.confirm_code_expires_at)
            if (
                row.confirm_code_hash is None
                or expires is None
                or now >= expires
                or row.confirm_attempts >= MAX_CONFIRM_ATTEMPTS
            ):
                _clear_code(row)
                db.commit()
                span.set_attribute("phone.outcome", "code_spent")
                return _json(
                    410, {"detail": "That code has expired. Ask for a new one."}
                )
            given = (
                code_hash(secret, row.user_id, row.phone_e164, code)
                if code.isdigit()
                else ""
            )
            if not codes_match(row.confirm_code_hash, given):
                row.confirm_attempts = (row.confirm_attempts or 0) + 1
                left = max(MAX_CONFIRM_ATTEMPTS - row.confirm_attempts, 0)
                if left == 0:
                    _clear_code(row)
                db.commit()
                span.set_attribute("phone.outcome", "wrong_code")
                return _json(
                    400, {"detail": "That code doesn't match.", "attempts_left": left}
                )
            row.confirmed_at = now
            _clear_code(row)
            db.commit()
        except SQLAlchemyError as exc:
            return _unavailable(db, exc)
        span.set_attribute("phone.outcome", "confirmed")
    logger.info("phone: number confirmed")
    return Confirmed(confirmed=True)


@router.delete("/phone", status_code=204)
async def delete_phone(
    current_user: User = Depends(require_auth),
    db: Session = Depends(get_db),
):
    """Stop texts and delete the number at once (the same as replying STOP)."""
    try:
        row = db.get(UserPhone, current_user.user_id)
        if row is not None:
            db.delete(row)
            db.commit()
    except SQLAlchemyError as exc:
        return _unavailable(db, exc)
    if row is not None:
        logger.info("phone: number deleted from Settings")
    return Response(status_code=204, headers={"Cache-Control": NO_STORE})
