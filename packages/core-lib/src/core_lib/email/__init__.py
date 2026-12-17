"""Sending email (#3576): one module, used by every job; it knows nothing about the API's models.

``send(OutgoingEmail(...)) -> SendResult``. Every message carries From, Reply-To, a footer with the reason, the postal
address and stop links, and the RFC 8058 ``List-Unsubscribe`` headers; ``build_mime`` refuses to build one without
them. Tokens for the stop links: ``make_token`` / ``read_token``. Transports: ``smtp``, ``console`` (default), ``fake``.

Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md``. Never log an address or a token.
"""

from core_lib.email.confirmation import (
    ConfirmationEmail,
    build_confirmation_mime,
    send_confirmation,
)
from core_lib.email.message import (
    ONE_CLICK_POST,
    STOP_ALL_LABEL,
    EmailRefused,
    OutgoingEmail,
    StopLink,
    build_mime,
    one_click_url,
    unsubscribe_page_url,
)
from core_lib.email.sender import SendResult, send
from core_lib.email.settings import EmailConfigError, EmailSettings, azure_smtp_username
from core_lib.email.tokens import (
    SCOPES,
    Scope,
    UnsubscribeClaim,
    make_token,
    read_token,
)
from core_lib.email.transports import (
    ConsoleTransport,
    FakeTransport,
    SmtpTransport,
    Transport,
    fake_outbox,
    get_transport,
    safe_headers,
)

__all__ = [
    "ONE_CLICK_POST",
    "SCOPES",
    "STOP_ALL_LABEL",
    "ConfirmationEmail",
    "ConsoleTransport",
    "EmailConfigError",
    "EmailRefused",
    "EmailSettings",
    "FakeTransport",
    "OutgoingEmail",
    "Scope",
    "SendResult",
    "SmtpTransport",
    "StopLink",
    "Transport",
    "UnsubscribeClaim",
    "azure_smtp_username",
    "build_confirmation_mime",
    "build_mime",
    "fake_outbox",
    "get_transport",
    "make_token",
    "one_click_url",
    "read_token",
    "safe_headers",
    "send",
    "send_confirmation",
    "unsubscribe_page_url",
]
