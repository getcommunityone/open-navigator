"""Unsubscribe from email with a signed link, no sign-in (#3576).

Every email carries stop links (one per place or topic, and "Stop all email from CommunityOne Navigator") and a
``List-Unsubscribe`` header; each holds a token made by ``core_lib.email.make_token`` (HMAC-SHA256 over the user id,
the scope and the place or topic key, signed with ``EMAIL_TOKEN_SECRET``; no email address, no expiry).

Routes (prefix ``/api/unsubscribe``), public:

* ``GET /api/unsubscribe?token=`` answers what the token would stop ("Stop Our Town Weekly for Tuscaloosa?") for the page
  ``/unsubscribe?token=``, and whether it is already stopped. Changes nothing.
* ``POST /api/unsubscribe`` stops it at once. The token comes in the query (the ``List-Unsubscribe`` address) or in the
  body (``{"token": …}`` from the page, or a form field). A body of ``List-Unsubscribe=One-Click`` (RFC 8058, a mail
  app's one-click button) is recorded as ``via='one_click'``, anything else as ``via='link'``.
  Scope ``place``/``topic`` sets ``social_follows.notify = false`` on that follow; scope ``all`` sets
  ``user_email_pref.all_off_at``. A stop that changes something is recorded in ``email_unsubscribe_event``.
* A bad or altered token: 400, "This link isn't valid; sign in to change your email settings".
* A database error: 503, with only the error's class name logged (its text quotes the user id and target).

Every answer, the 400 included, sends ``Cache-Control: no-store``, and the route is not on the response cache allowlist
(``tests/test_response_cache_allowlist_3540.py`` lists ``/api/unsubscribe`` as never). Answers are built here rather
than raised, because the app's HTTPException handler drops response headers.

Privacy (AGENTS.md "Our users' data"): logs and spans hold the scope and how it came in, never the token, the user id,
the target or an address. Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Literal
from urllib.parse import parse_qs

from core_lib.email import EmailConfigError, EmailSettings, UnsubscribeClaim, read_token
from core_lib.notify.newsletter import newsletter_for
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import EmailUnsubscribeEvent, SocialFollow, User, UserEmailPref
from api.routes import follows

router = APIRouter(prefix="/unsubscribe", tags=["email"])
tracer = trace.get_tracer(__name__)

NO_STORE = {"Cache-Control": "no-store"}
INVALID_LINK = "This link isn't valid; sign in to change your email settings"
NOT_SET_UP = "Unsubscribe links aren't set up on this server yet."
UNAVAILABLE = (
    "We couldn't change your email settings just now. Please try again in a minute."
)
MAX_BODY = 8192
Via = Literal["link", "one_click"]


class UnsubscribeAnswer(BaseModel):
    """What a token stops. ``stopped`` is whether it is stopped now (already, for GET; after this call, for POST)."""

    scope: Literal["place", "topic", "all"]
    target_id: str | None = None
    # The place or topic name; None for "all", or when the site no longer serves that place or topic.
    label: str | None = None
    # What stops, in words: "Our Town Weekly for Tuscaloosa", "alerts for Data centers", "all email from CommunityOne Navigator".
    what: str
    stopped: bool


def _answer(status: int, content: dict) -> JSONResponse:
    return JSONResponse(status_code=status, content=content, headers=NO_STORE)


def _secret() -> str | None:
    try:
        return EmailSettings.from_env().require_token_secret()
    except EmailConfigError:
        return None


def _claim(token: str | None) -> UnsubscribeClaim | JSONResponse:
    secret = _secret()
    if secret is None:
        logger.warning(
            "unsubscribe: EMAIL_TOKEN_SECRET is not set; every link is refused"
        )
        return _answer(503, {"detail": NOT_SET_UP})
    claim = read_token((token or "").strip(), secret=secret)
    if claim is None:
        logger.info("unsubscribe: link not valid")
        return _answer(400, {"detail": INVALID_LINK})
    return claim


def _db_failed(db: Session, exc: SQLAlchemyError) -> JSONResponse:
    """A database error as a 503 with only its class name logged: its text quotes the bound parameters (the user id
    and the target), which must never reach a log or a span."""
    db.rollback()
    logger.warning("unsubscribe: database error {}", type(exc).__name__)
    return _answer(503, {"detail": UNAVAILABLE})


def _what(db: Session, claim: UnsubscribeClaim) -> tuple[str | None, str]:
    if claim.scope == "all":
        return None, "all email from CommunityOne Navigator"
    label = follows._labels(db, claim.scope, [claim.target]).get(claim.target)
    if claim.scope == "place":
        return (
            label,
            newsletter_for(label or "this place"),
        )
    return label, f"alerts for {label}" if label else "alerts for this topic"


def _user_exists(db: Session, user_id: int) -> bool:
    return db.query(User.user_id).filter(User.user_id == user_id).first() is not None


def _all_off(db: Session, user_id: int) -> bool:
    pref = db.get(UserEmailPref, user_id)
    return pref is not None and pref.all_off_at is not None


def _notify_on(db: Session, claim: UnsubscribeClaim) -> bool:
    on = (
        db.query(SocialFollow.notify)
        .filter(
            SocialFollow.follower_id == claim.user_id,
            SocialFollow.target_type == claim.scope,
            SocialFollow.target_uid == claim.target,
        )
        .scalar()
    )
    return bool(on)


def _is_stopped(db: Session, claim: UnsubscribeClaim) -> bool:
    if not _user_exists(db, claim.user_id) or _all_off(db, claim.user_id):
        return True
    return claim.scope != "all" and not _notify_on(db, claim)


def _stop(db: Session, claim: UnsubscribeClaim, via: Via) -> bool:
    """Stop what ``claim`` names; True when that changed something (and was recorded)."""
    if not _user_exists(db, claim.user_id):
        return False  # account deleted: nothing left to stop, nothing to record
    now = datetime.now(UTC)
    if claim.scope == "all":
        pref = db.get(UserEmailPref, claim.user_id)
        if pref is None:
            db.add(UserEmailPref(user_id=claim.user_id, all_off_at=now, updated_at=now))
            changed = True
        elif pref.all_off_at is None:
            pref.all_off_at = now
            pref.updated_at = now
            changed = True
        else:
            changed = False
    else:
        updated = (
            db.query(SocialFollow)
            .filter(
                SocialFollow.follower_id == claim.user_id,
                SocialFollow.target_type == claim.scope,
                SocialFollow.target_uid == claim.target,
                SocialFollow.notify.is_(True),
            )
            .update(
                {SocialFollow.notify: False, SocialFollow.notify_changed_at: now},
                synchronize_session=False,
            )
        )
        changed = updated > 0
    if changed:
        db.add(
            EmailUnsubscribeEvent(
                user_id=claim.user_id,
                scope=claim.scope,
                target_uid=claim.target,
                via=via,
                created_at=now,
            )
        )
    try:
        db.commit()
    except IntegrityError:
        # A second click racing the first created the preference row first: it is stopped either way.
        db.rollback()
        return False
    return changed


def _read_body(raw: bytes, content_type: str) -> tuple[str | None, bool]:
    """(token from the body, whether the body is RFC 8058's ``List-Unsubscribe=One-Click``)."""
    if not raw or len(raw) > MAX_BODY:
        return None, False
    text = raw.decode("utf-8", errors="replace")
    ctype = content_type.split(";", 1)[0].strip().lower()
    if ctype == "application/json":
        try:
            data = json.loads(text)
        except ValueError:
            return None, False
        token = data.get("token") if isinstance(data, dict) else None
        return (token if isinstance(token, str) else None), False
    if ctype == "multipart/form-data":
        # Mail apps send the one field; no need for a multipart parser to see it.
        one_click = 'name="List-Unsubscribe"' in text and "One-Click" in text
        return None, one_click
    fields = parse_qs(text, keep_blank_values=True)
    token = (fields.get("token") or [None])[0]
    return token, fields.get("List-Unsubscribe") == ["One-Click"]


@router.get("", response_model=UnsubscribeAnswer)
async def describe(token: str | None = Query(None), db: Session = Depends(get_db)):
    """What the token would stop, and whether it is already stopped. Changes nothing."""
    claim = _claim(token)
    if isinstance(claim, JSONResponse):
        return claim
    with tracer.start_as_current_span("unsubscribe.describe") as span:
        span.set_attribute("unsubscribe.scope", claim.scope)
        try:
            label, what = _what(db, claim)
            stopped = _is_stopped(db, claim)
        except (
            SQLAlchemyError
        ) as exc:  # caught inside the span, so its text isn't recorded there either
            span.set_attribute("unsubscribe.error", type(exc).__name__)
            return _db_failed(db, exc)
    body = UnsubscribeAnswer(
        scope=claim.scope,
        target_id=claim.target,
        label=label,
        what=what,
        stopped=stopped,
    )
    return _answer(200, body.model_dump())


@router.post("", response_model=UnsubscribeAnswer)
async def unsubscribe(
    request: Request, token: str | None = Query(None), db: Session = Depends(get_db)
):
    """Stop it now: the page's button and mail apps' one-click button (RFC 8058) both call this."""
    raw = await request.body()
    body_token, one_click = _read_body(raw, request.headers.get("content-type", ""))
    claim = _claim(token or body_token)
    if isinstance(claim, JSONResponse):
        return claim
    via: Via = "one_click" if one_click else "link"
    with tracer.start_as_current_span("unsubscribe.stop") as span:
        span.set_attribute("unsubscribe.scope", claim.scope)
        span.set_attribute("unsubscribe.via", via)
        try:
            changed = _stop(db, claim, via)
            label, what = _what(db, claim)
        except (
            SQLAlchemyError
        ) as exc:  # caught inside the span, so its text isn't recorded there either
            span.set_attribute("unsubscribe.error", type(exc).__name__)
            return _db_failed(db, exc)
    logger.info(
        "unsubscribe: {} via {} ({})",
        claim.scope,
        via,
        "stopped" if changed else "already off",
    )
    body = UnsubscribeAnswer(
        scope=claim.scope, target_id=claim.target, label=label, what=what, stopped=True
    )
    return _answer(200, body.model_dump())
