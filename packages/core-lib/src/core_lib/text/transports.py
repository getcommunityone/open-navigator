"""Where a text goes (#3783): ``console`` (local, default), ``fake`` (tests) or ``twilio``.

Each transport has ``name`` and ``deliver(text, settings) -> provider message id``. None of them logs the number or the
body: ``console`` writes only the segment count and the body's length.
"""

from __future__ import annotations

from typing import Protocol

import httpx
from loguru import logger

from core_lib.text.message import OutgoingText
from core_lib.text.settings import TextConfigError, TextSettings

TWILIO_API = "https://api.twilio.com/2010-04-01"


class Transport(Protocol):
    name: str

    def deliver(self, text: OutgoingText) -> str | None: ...


class ConsoleTransport:
    """Local work: logs that a text would go out and sends nothing. The default when ``TEXT_TRANSPORT`` is unset."""

    name = "console"

    def deliver(self, text: OutgoingText) -> str | None:
        logger.info(
            "text (console transport, not sent): to=[phone] segments={} chars={}",
            text.segments,
            len(text.body),
        )
        return None


class FakeTransport:
    """Tests: keeps every text in ``sent`` and never touches the network. ``fail_with`` makes deliveries raise."""

    name = "fake"

    def __init__(self) -> None:
        self.sent: list[OutgoingText] = []
        self.fail_with: Exception | None = None

    def deliver(self, text: OutgoingText) -> str | None:
        if self.fail_with is not None:
            raise self.fail_with
        self.sent.append(text)
        return f"SMfake{len(self.sent):06d}"


class TwilioTransport:
    """Twilio's Messages API, authenticated with an API key, sent through the Messaging Service.

    ``client`` is for tests (an ``httpx.Client`` with a ``MockTransport``); no test reaches Twilio.
    """

    name = "twilio"

    def __init__(
        self, settings: TextSettings, *, client: httpx.Client | None = None
    ) -> None:
        missing = [
            n
            for n, v in (
                ("TWILIO_ACCOUNT_SID", settings.account_sid),
                ("TWILIO_API_KEY_SID", settings.api_key_sid),
                ("TWILIO_API_KEY_SECRET", settings.api_key_secret),
                ("TWILIO_MESSAGING_SERVICE_SID", settings.messaging_service_sid),
            )
            if not v
        ]
        if missing:
            raise TextConfigError(f"TEXT_TRANSPORT=twilio needs {', '.join(missing)}")
        self._settings = settings
        self._client = client

    def deliver(self, text: OutgoingText) -> str | None:
        s = self._settings
        url = f"{TWILIO_API}/Accounts/{s.account_sid}/Messages.json"
        data = {
            "To": text.to,
            "MessagingServiceSid": s.messaging_service_sid,
            "Body": text.body,
        }
        auth = (s.api_key_sid, s.api_key_secret)
        if self._client is not None:
            resp = self._client.post(url, data=data, auth=auth)
        else:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, data=data, auth=auth)
        resp.raise_for_status()
        return str(resp.json().get("sid") or "") or None


_FAKE = FakeTransport()


def fake_outbox() -> FakeTransport:
    """The process-wide fake transport ``TEXT_TRANSPORT=fake`` uses."""
    return _FAKE


def get_transport(settings: TextSettings) -> Transport:
    if settings.transport == "twilio":
        return TwilioTransport(settings)
    if settings.transport == "fake":
        return _FAKE
    return ConsoleTransport()
