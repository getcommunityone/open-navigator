"""Sending text messages (#3783): one module, used by every job; it knows nothing about the API's models.

``send(OutgoingText(to, body)) -> SendResult``. A text is refused unless the number is E.164 and the body says how to
stop. Transports: ``console`` (default), ``fake`` and ``twilio``. Incoming requests: ``is_valid_signature``.
Confirming a number: ``normalize_us_phone``, ``new_code``, ``code_hash``, ``codes_match``, ``code_text``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts"). Never log a number, a code or a
message body.
"""

from core_lib.sms.confirm import (
    CODE_TTL_MINUTES,
    MAX_CODES_PER_DAY,
    MAX_CONFIRM_ATTEMPTS,
    RESEND_AFTER_SECONDS,
    code_hash,
    code_text,
    codes_match,
    new_code,
    normalize_us_phone,
)
from core_lib.sms.message import (
    MAX_SEGMENTS,
    OutgoingText,
    TextRefused,
    is_e164,
    segment_count,
)
from core_lib.sms.sender import SendResult, send
from core_lib.sms.settings import TextConfigError, TextSettings
from core_lib.sms.signature import compute_signature, is_valid_signature
from core_lib.sms.transports import (
    ConsoleTransport,
    FakeTransport,
    Transport,
    TwilioTransport,
    fake_outbox,
    get_transport,
)

__all__ = [
    "CODE_TTL_MINUTES",
    "MAX_CODES_PER_DAY",
    "MAX_CONFIRM_ATTEMPTS",
    "MAX_SEGMENTS",
    "RESEND_AFTER_SECONDS",
    "ConsoleTransport",
    "FakeTransport",
    "OutgoingText",
    "SendResult",
    "TextConfigError",
    "TextRefused",
    "TextSettings",
    "Transport",
    "TwilioTransport",
    "code_hash",
    "code_text",
    "codes_match",
    "compute_signature",
    "fake_outbox",
    "get_transport",
    "is_e164",
    "is_valid_signature",
    "new_code",
    "normalize_us_phone",
    "segment_count",
    "send",
]
