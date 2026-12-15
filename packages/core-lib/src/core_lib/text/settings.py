"""Text message settings, read from the environment (#3783).

Names: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Texts") and ``.env.example``. Production
values live in Key Vault; nothing secret has a default here.

* ``TEXT_TRANSPORT``: ``console`` (default: logs, sends nothing), ``fake`` (in memory, for tests) or ``twilio``.
* ``TWILIO_ACCOUNT_SID``: the account the messages are sent under (``AC…``).
* ``TWILIO_API_KEY_SID`` / ``TWILIO_API_KEY_SECRET``: a Twilio API key; the REST calls authenticate with it.
* ``TWILIO_AUTH_TOKEN``: only checks the signature on incoming requests (``core_lib.text.signature``).
* ``TWILIO_MESSAGING_SERVICE_SID``: the Messaging Service (``MG…``) that holds the registered sender number.
* ``TEXT_MONTHLY_LIMIT``: the most texts the alert job may send in a calendar month. Unset means the job sends none.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

TRANSPORTS: tuple[str, ...] = ("console", "fake", "twilio")


class TextConfigError(ValueError):
    """A setting the chosen transport needs is missing or malformed. The message names the setting, never its value."""


def _get(env: Mapping[str, str], name: str) -> str:
    return (env.get(name) or "").strip()


@dataclass(frozen=True)
class TextSettings:
    transport: str = "console"
    account_sid: str = ""
    api_key_sid: str = ""
    api_key_secret: str = ""
    auth_token: str = ""
    messaging_service_sid: str = ""
    monthly_limit: int | None = None

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> TextSettings:
        env = os.environ if env is None else env
        transport = (_get(env, "TEXT_TRANSPORT") or "console").lower()
        if transport not in TRANSPORTS:
            raise TextConfigError(
                f"TEXT_TRANSPORT must be one of {', '.join(TRANSPORTS)}"
            )
        limit_text = _get(env, "TEXT_MONTHLY_LIMIT")
        limit: int | None = None
        if limit_text:
            try:
                limit = int(limit_text)
            except ValueError as exc:
                raise TextConfigError(
                    "TEXT_MONTHLY_LIMIT must be a whole number"
                ) from exc
            if limit < 0:
                raise TextConfigError("TEXT_MONTHLY_LIMIT must not be negative")
        return cls(
            transport=transport,
            account_sid=_get(env, "TWILIO_ACCOUNT_SID"),
            api_key_sid=_get(env, "TWILIO_API_KEY_SID"),
            api_key_secret=env.get("TWILIO_API_KEY_SECRET") or "",
            auth_token=env.get("TWILIO_AUTH_TOKEN") or "",
            messaging_service_sid=_get(env, "TWILIO_MESSAGING_SERVICE_SID"),
            monthly_limit=limit,
        )
