"""``send(message) -> SendResult``: the one way any job sends an email (#3576)."""

from __future__ import annotations

import smtplib
from dataclasses import dataclass

from loguru import logger

from core_lib.email.message import OutgoingEmail, build_mime
from core_lib.email.settings import EmailSettings
from core_lib.email.transports import Transport, get_transport


@dataclass(frozen=True)
class SendResult:
    """What happened to one message. ``error`` is an exception class name only, never its text (which can quote the
    address)."""

    ok: bool
    transport: str
    provider_message_id: str | None = None
    error: str | None = None


def send(
    message: OutgoingEmail,
    *,
    settings: EmailSettings | None = None,
    transport: Transport | None = None,
) -> SendResult:
    """Build ``message`` (``EmailRefused`` when a required part is missing) and hand it to the transport.

    A delivery failure (SMTP refusal, network error) comes back as ``SendResult(ok=False)``; the caller stores it as a
    failed send. The settings default to the environment (``EmailSettings.from_env``), the transport to
    ``EMAIL_TRANSPORT`` (``console`` when unset).
    """
    settings = settings or EmailSettings.from_env()
    mime = build_mime(message, settings)
    transport = transport or get_transport(settings)
    try:
        message_id = transport.deliver(mime, settings.sender_address, message.to)
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning(
            "email send failed via {}: {}", transport.name, type(exc).__name__
        )
        return SendResult(ok=False, transport=transport.name, error=type(exc).__name__)
    return SendResult(ok=True, transport=transport.name, provider_message_id=message_id)
