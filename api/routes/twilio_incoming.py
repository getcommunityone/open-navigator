"""Replies to our text alerts (#3783): ``POST /api/webhooks/twilio/incoming``, called by Twilio.

* A request without a valid ``X-Twilio-Signature`` is refused (403) before its fields are read
  (``core_lib.sms.is_valid_signature``, keyed with ``TWILIO_AUTH_TOKEN``). With no token configured every request is
  refused. The URL Twilio signed is ``TWILIO_WEBHOOK_URL`` when set (the address entered in Twilio), else this
  request's URL with the proxy's ``X-Forwarded-Proto`` and ``Host``.
* **STOP** (and Twilio's other opt-out words: STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT, OPTOUT, REVOKE, "STOP ALL"),
  or Twilio's ``OptOutType=STOP``: the sender's ``user_phone`` row is deleted at once, so no alert goes to that number
  again and the number is gone. Twilio itself sends the confirmation and blocks further texts to the number, so we
  answer with an empty TwiML ``<Response/>``.
* **HELP** (or INFO): we answer who we are and how to stop, as TwiML.
* **START** (UNSTOP, YES): nothing is turned back on here; the reply says to add the number again in Settings, which
  asks for a new code.
* Anything else: an empty ``<Response/>``. The message body is not stored.

Logs and spans carry the kind of reply only (stop, help, start, other), never the number or the body.
Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts").
"""

from __future__ import annotations

import os
from xml.sax.saxutils import escape

from core_lib.sms import TextSettings, is_valid_signature, normalize_us_phone
from fastapi import APIRouter, Depends, Request, Response
from loguru import logger
from opentelemetry import trace
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.database import get_db
from api.models import UserPhone
from api.seo import site_url

router = APIRouter(prefix="/webhooks/twilio", tags=["text alerts"])
tracer = trace.get_tracer(__name__)

STOP_WORDS = frozenset(
    {
        "STOP",
        "STOPALL",
        "STOP ALL",
        "UNSUBSCRIBE",
        "CANCEL",
        "END",
        "QUIT",
        "OPTOUT",
        "REVOKE",
    }
)
HELP_WORDS = frozenset({"HELP", "INFO"})
START_WORDS = frozenset({"START", "UNSTOP", "YES"})
TWIML = "application/xml"


def get_text_settings() -> TextSettings:
    return TextSettings.from_env()


def get_webhook_url() -> str | None:
    return (os.getenv("TWILIO_WEBHOOK_URL") or "").strip() or None


def help_text() -> str:
    return (
        "CommunityOne Navigator: texts when something you follow is coming up. "
        f"Reply STOP to stop texts. Manage texts at {site_url()}"
    )


def start_text() -> str:
    return f"CommunityOne Navigator: texts are off for this number. To turn them back on, add your number in Settings at {site_url()}"


def keyword(body: str) -> str:
    """``stop``, ``help``, ``start`` or ``other`` for a reply's text (case and spacing ignored)."""
    word = " ".join((body or "").upper().split()).strip(".!")
    if word in STOP_WORDS:
        return "stop"
    if word in HELP_WORDS:
        return "help"
    if word in START_WORDS:
        return "start"
    return "other"


def _twiml(message: str | None = None, status: int = 200) -> Response:
    inner = f"<Message>{escape(message)}</Message>" if message else ""
    body = f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>'
    return Response(
        content=body,
        media_type=TWIML,
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


def _signed_url(request: Request, configured: str | None) -> str:
    if configured:
        return configured
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    host = request.headers.get("host") or request.url.netloc
    query = f"?{request.url.query}" if request.url.query else ""
    return f"{proto}://{host}{request.url.path}{query}"


@router.post("/incoming", include_in_schema=False)
async def twilio_incoming(
    request: Request,
    db: Session = Depends(get_db),
    settings: TextSettings = Depends(get_text_settings),
    webhook_url: str | None = Depends(get_webhook_url),
):
    """STOP deletes the number at once; HELP answers who we are and how to stop."""
    with tracer.start_as_current_span("twilio.incoming") as span:
        form = await request.form()
        params = [(k, v) for k, v in form.multi_items() if isinstance(v, str)]
        if not is_valid_signature(
            settings.auth_token,
            _signed_url(request, webhook_url),
            params,
            request.headers.get("x-twilio-signature"),
        ):
            span.set_attribute("twilio.outcome", "bad_signature")
            logger.warning("twilio incoming: refused, signature missing or wrong")
            return Response(status_code=403, headers={"Cache-Control": "no-store"})

        fields = dict(params)
        kind = keyword(fields.get("Body", ""))
        if (fields.get("OptOutType") or "").upper() == "STOP":
            kind = "stop"
        span.set_attribute("twilio.outcome", kind)

        if kind == "stop":
            phone = normalize_us_phone(fields.get("From"))
            deleted = 0
            if phone is not None:
                try:
                    deleted = (
                        db.execute(
                            delete(UserPhone).where(UserPhone.phone_e164 == phone)
                        ).rowcount
                        or 0
                    )
                    db.commit()
                except SQLAlchemyError as exc:
                    db.rollback()
                    logger.error(
                        "twilio incoming: database error {}", type(exc).__name__
                    )
                    # 500 makes Twilio retry the webhook, so the stop isn't lost.
                    return Response(
                        status_code=500, headers={"Cache-Control": "no-store"}
                    )
            logger.info("twilio incoming: stop ({} number deleted)", deleted)
            return _twiml()
        if kind == "help":
            logger.info("twilio incoming: help")
            return _twiml(help_text())
        if kind == "start":
            logger.info("twilio incoming: start")
            return _twiml(start_text())
        return _twiml()
