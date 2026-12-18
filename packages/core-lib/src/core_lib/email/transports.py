"""Where a built message goes (#3576): ``smtp`` (Azure Communication Services), ``console`` (local) or ``fake`` (tests).

Each transport has ``name`` and ``deliver(mime, envelope_from, to) -> provider message id``. None of them logs an
address or a token: ``console`` writes the subject, the size and the headers with the recipient replaced by
``[recipient]``, any other address by ``[address]`` and token values by ``[token]``.
"""

from __future__ import annotations

import re
import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from loguru import logger

from core_lib.email.settings import EmailConfigError, EmailSettings

_ADDRESS = re.compile(r"[^\s<>\"',;:()]+@[^\s<>\"',;:()]+")
_TOKEN = re.compile(r"(token=)[^&\s>\"']+", re.IGNORECASE)


def safe_header_value(value: str) -> str:
    """``value`` with every email address and token value blanked, for a log line."""
    return _TOKEN.sub(r"\1[token]", _ADDRESS.sub("[address]", value))


def safe_headers(mime: EmailMessage) -> dict[str, str]:
    """The message's headers for a log line: the recipient as ``[recipient]``, addresses and tokens blanked."""
    out: dict[str, str] = {}
    for name, value in mime.items():
        if name.lower() in {"to", "cc", "bcc"}:
            out[name] = "[recipient]"
        else:
            out[name] = safe_header_value(str(value))
    return out


SMTPS_PORT = 465  # implicit TLS; any other port uses STARTTLS


class Transport(Protocol):
    name: str

    def deliver(
        self, mime: EmailMessage, envelope_from: str, to: str
    ) -> str | None: ...


class ConsoleTransport:
    """Local work: logs what would be sent and sends nothing. The default when ``EMAIL_TRANSPORT`` is unset."""

    name = "console"

    def deliver(self, mime: EmailMessage, envelope_from: str, to: str) -> str | None:
        size = len(mime.as_bytes())
        logger.info(
            "email (console transport, not sent): subject={!r} bytes={} headers={}",
            safe_header_value(str(mime["Subject"] or "")),
            size,
            safe_headers(mime),
        )
        return str(mime["Message-ID"] or "") or None


class FakeTransport:
    """Tests: keeps every message in ``sent`` (with its envelope) and never touches the network.

    ``fail_with`` makes the next deliveries raise that exception, to test a failed send.
    """

    name = "fake"

    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []
        self.envelopes: list[tuple[str, str]] = []
        self.fail_with: Exception | None = None

    def deliver(self, mime: EmailMessage, envelope_from: str, to: str) -> str | None:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(mime)
        self.envelopes.append((envelope_from, to))
        return str(mime["Message-ID"] or "") or None


class SmtpTransport:
    """SMTP with STARTTLS and a login: Azure Communication Services at ``smtp.azurecomm.net:587``.

    The user name is ``<ACS resource name>.<Entra app client id>.<tenant id>`` and the password is that app's client
    secret. Python's ``smtplib`` does it, so no new package; another provider means changing settings only.
    """

    name = "smtp"

    def __init__(
        self, host: str, port: int, user: str, password: str, *, timeout: float = 30.0
    ) -> None:
        missing = [
            n
            for n, v in (
                ("SMTP_HOST", host),
                ("SMTP_USER", user),
                ("SMTP_PASSWORD", password),
            )
            if not v
        ]
        if missing:
            raise EmailConfigError(f"EMAIL_TRANSPORT=smtp needs {', '.join(missing)}")
        self.host, self.port, self.user, self._password, self.timeout = (
            host,
            port,
            user,
            password,
            timeout,
        )

    def deliver(self, mime: EmailMessage, envelope_from: str, to: str) -> str | None:
        context = ssl.create_default_context()
        if self.port == SMTPS_PORT:
            # Port 465 is TLS from the first byte (some networks block 587, #4445).
            with smtplib.SMTP_SSL(
                self.host, self.port, timeout=self.timeout, context=context
            ) as smtp:
                smtp.login(self.user, self._password)
                smtp.send_message(mime, from_addr=envelope_from, to_addrs=[to])
            return str(mime["Message-ID"] or "") or None
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
            smtp.login(self.user, self._password)
            smtp.send_message(mime, from_addr=envelope_from, to_addrs=[to])
        return str(mime["Message-ID"] or "") or None


_FAKE = FakeTransport()


def fake_outbox() -> FakeTransport:
    """The process-wide fake transport ``EMAIL_TRANSPORT=fake`` uses."""
    return _FAKE


def get_transport(settings: EmailSettings) -> Transport:
    if settings.transport == "smtp":
        return SmtpTransport(
            settings.smtp_host,
            settings.smtp_port,
            settings.smtp_user,
            settings.smtp_password,
        )
    if settings.transport == "fake":
        return _FAKE
    return ConsoleTransport()
