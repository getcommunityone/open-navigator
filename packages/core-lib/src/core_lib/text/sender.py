"""``send(text) -> SendResult``: the one way any job sends a text (#3783)."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
from loguru import logger

from core_lib.text.message import OutgoingText
from core_lib.text.settings import TextSettings
from core_lib.text.transports import Transport, get_transport


@dataclass(frozen=True)
class SendResult:
    """What happened to one text. ``error`` is an exception class name only, never its text (which can quote the
    number)."""

    ok: bool
    transport: str
    segments: int
    provider_message_id: str | None = None
    error: str | None = None


def send(
    text: OutgoingText,
    *,
    settings: TextSettings | None = None,
    transport: Transport | None = None,
) -> SendResult:
    """Hand ``text`` to the transport. A delivery failure comes back as ``SendResult(ok=False)``.

    The settings default to the environment, the transport to ``TEXT_TRANSPORT`` (``console`` when unset).
    """
    transport = transport or get_transport(settings or TextSettings.from_env())
    try:
        message_id = transport.deliver(text)
    except (httpx.HTTPError, OSError) as exc:
        logger.warning(
            "text send failed via {}: {}", transport.name, type(exc).__name__
        )
        return SendResult(
            ok=False,
            transport=transport.name,
            segments=text.segments,
            error=type(exc).__name__,
        )
    return SendResult(
        ok=True,
        transport=transport.name,
        segments=text.segments,
        provider_message_id=message_id,
    )
