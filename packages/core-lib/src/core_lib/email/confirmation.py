"""The transactional confirmation email for an email-only sign-up (#4251).

A reader who gave only an address has no account yet, so there is no user id to bind stop links to. ``OutgoingEmail``
(``core_lib.email.message``) refuses a message without them, and that stays: this is a separate, explicit message type
for exactly one kind of mail, "press this link to confirm". It sends nothing else, carries one link, and the footer
says "If you didn't ask for this, ignore this email and nothing more will come." Same sender, Reply-To and postal
address checks as every other email. Never log an address or the link (its token confirms the sign-up).
"""

from __future__ import annotations

import html
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from loguru import logger

from core_lib.email.message import (
    _ADDRESS,
    _POLICY,
    EmailRefused,
    _is_link,
    _no_newline,
)
from core_lib.email.sender import SendResult
from core_lib.email.settings import EmailSettings
from core_lib.email.transports import Transport, get_transport

IGNORE_LINE = (
    "If you didn't ask for this, ignore this email and nothing more will come."
)


@dataclass(frozen=True)
class ConfirmationEmail:
    """One confirmation email: ``confirm_url`` is ``<site>/newsletter/confirm?token=…``; ``place_name`` is for the text."""

    to: str
    subject: str
    confirm_url: str
    place_name: str


def _check(message: ConfirmationEmail, settings: EmailSettings) -> None:
    missing: list[str] = []
    if not settings.sender_address:
        missing.append("From (EMAIL_FROM)")
    if not settings.reply_to_header:
        missing.append("Reply-To (EMAIL_REPLY_TO)")
    if not settings.postal_address:
        missing.append("postal address (EMAIL_POSTAL_ADDRESS)")
    if not _ADDRESS.match(message.to or ""):
        missing.append("a recipient address")
    if not (message.subject or "").strip():
        missing.append("subject")
    if not (message.place_name or "").strip():
        missing.append("place name")
    if not _is_link(message.confirm_url or ""):
        missing.append("the confirm link")
    if missing:
        raise EmailRefused("email not built, missing: " + "; ".join(missing))
    _no_newline("subject", message.subject)
    _no_newline("place name", message.place_name)
    _no_newline("postal address", settings.postal_address)


def build_confirmation_mime(
    message: ConfirmationEmail, settings: EmailSettings
) -> EmailMessage:
    """The MIME message, or ``EmailRefused`` when a required part is missing."""
    _check(message, settings)
    who = settings.sender_name or "CommunityOne Navigator"
    place = message.place_name.strip()
    text = (
        f"Confirm Our Town Weekly for {place}.\n\n"
        f"Press this link to start getting it:\n{message.confirm_url}\n\n"
        f"--\n{IGNORE_LINE}\n{who}, {settings.postal_address}\n"
    )
    e = html.escape
    page = (
        "<html><body>"
        f"<p>Confirm Our Town Weekly for {e(place)}.</p>"
        f'<p><a href="{e(message.confirm_url, quote=True)}">Press here to start getting it</a></p>'
        '<hr style="border:none;border-top:1px solid #ddd;margin:24px 0 12px">'
        f'<div style="font-size:12px;color:#555;line-height:1.5"><p>{e(IGNORE_LINE)}</p>'
        f"<p>{e(who)}, {e(settings.postal_address)}</p></div>"
        "</body></html>"
    )
    mime = EmailMessage(policy=_POLICY)
    mime["From"] = settings.sender
    mime["To"] = message.to
    mime["Reply-To"] = settings.reply_to_header
    mime["Subject"] = message.subject.strip()
    mime["Date"] = formatdate(usegmt=True)
    mime["Message-ID"] = make_msgid(domain=settings.sender_domain)
    mime["Auto-Submitted"] = "auto-generated"
    mime.set_content(text, cte="quoted-printable")
    mime.add_alternative(page, subtype="html", cte="quoted-printable")
    return mime


def send_confirmation(
    message: ConfirmationEmail,
    *,
    settings: EmailSettings | None = None,
    transport: Transport | None = None,
) -> SendResult:
    """Build and send; a delivery failure comes back as ``SendResult(ok=False)`` with the exception class name only."""
    settings = settings or EmailSettings.from_env()
    mime = build_confirmation_mime(message, settings)
    transport = transport or get_transport(settings)
    try:
        message_id = transport.deliver(mime, settings.sender_address, message.to)
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning(
            "confirmation email failed via {}: {}", transport.name, type(exc).__name__
        )
        return SendResult(ok=False, transport=transport.name, error=type(exc).__name__)
    return SendResult(ok=True, transport=transport.name, provider_message_id=message_id)
