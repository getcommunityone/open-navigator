"""Sending text messages (#3783): one module, used by every job; it knows nothing about the API's models.

``send(OutgoingText(to, body)) -> SendResult``. A text is refused unless the number is E.164 and the body says how to
stop. Transports: ``console`` (default), ``fake`` and ``twilio``. Incoming requests: ``is_valid_signature``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts"). Never log a number, a code or a
message body.
"""

from core_lib.text.message import (
    MAX_SEGMENTS,
    OutgoingText,
    TextRefused,
    is_e164,
    segment_count,
)
from core_lib.text.sender import SendResult, send
from core_lib.text.settings import TextConfigError, TextSettings
from core_lib.text.signature import compute_signature, is_valid_signature
from core_lib.text.transports import (
    ConsoleTransport,
    FakeTransport,
    Transport,
    TwilioTransport,
    fake_outbox,
    get_transport,
)

__all__ = [
    "MAX_SEGMENTS",
    "ConsoleTransport",
    "FakeTransport",
    "OutgoingText",
    "SendResult",
    "TextConfigError",
    "TextRefused",
    "TextSettings",
    "Transport",
    "TwilioTransport",
    "compute_signature",
    "fake_outbox",
    "get_transport",
    "is_e164",
    "is_valid_signature",
    "segment_count",
    "send",
]
