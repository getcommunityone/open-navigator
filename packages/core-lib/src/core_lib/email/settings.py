"""Email settings, read from the environment (#3576).

Names and defaults: ``web_docs/docs/development/weekly-email-and-alerts-design.md`` ("Sending") and ``.env.example``.
Production values live in Key Vault and the repository secrets; nothing secret has a default here.

* ``EMAIL_TRANSPORT``: ``console`` (default: logs, sends nothing), ``smtp`` or ``fake`` (in memory, for tests).
* ``SMTP_HOST`` / ``SMTP_PORT``: Azure Communication Services SMTP, ``smtp.azurecomm.net`` port 587 with STARTTLS.
* ``SMTP_USER``: ``<ACS resource name>.<Entra app client id>.<tenant id>`` (``azure_smtp_username``).
* ``SMTP_PASSWORD``: that Entra app's client secret.
* ``EMAIL_FROM``: ``CommunityOne Navigator <support@communityone.com>`` unless set.
* ``EMAIL_REPLY_TO``: defaults to the ``EMAIL_FROM`` address.
* ``EMAIL_POSTAL_ADDRESS``: the CAN-SPAM postal address in every footer. No default: without it nothing is built.
* ``EMAIL_TOKEN_SECRET``: the HMAC key for unsubscribe tokens (at least 32 characters).
* ``PUBLIC_SITE_URL``: the site the unsubscribe links point at, for example ``https://www.communityone.com``.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from email.headerregistry import Address
from email.utils import parseaddr

TRANSPORTS: tuple[str, ...] = ("console", "smtp", "fake")
DEFAULT_FROM = "CommunityOne Navigator <support@communityone.com>"
DEFAULT_SMTP_HOST = "smtp.azurecomm.net"
DEFAULT_SMTP_PORT = 587
MIN_TOKEN_SECRET_LENGTH = 32


class EmailConfigError(ValueError):
    """A setting the chosen transport needs is missing or malformed. The message names the setting, never its value."""


def azure_smtp_username(
    acs_resource_name: str, entra_client_id: str, tenant_id: str
) -> str:
    """The SMTP user name Azure Communication Services expects: ``<ACS resource>.<Entra app client id>.<tenant id>``."""
    parts = [p.strip() for p in (acs_resource_name, entra_client_id, tenant_id)]
    if not all(parts):
        raise EmailConfigError(
            "azure_smtp_username needs the ACS resource name, the app client id and the tenant id"
        )
    return ".".join(parts)


def _get(env: Mapping[str, str], name: str) -> str:
    return (env.get(name) or "").strip()


@dataclass(frozen=True)
class EmailSettings:
    transport: str = "console"
    smtp_host: str = DEFAULT_SMTP_HOST
    smtp_port: int = DEFAULT_SMTP_PORT
    smtp_user: str = ""
    smtp_password: str = ""
    sender: str = DEFAULT_FROM
    reply_to: str = ""
    postal_address: str = ""
    token_secret: str = ""
    public_site_url: str = ""

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> EmailSettings:
        env = os.environ if env is None else env
        transport = (_get(env, "EMAIL_TRANSPORT") or "console").lower()
        if transport not in TRANSPORTS:
            raise EmailConfigError(
                f"EMAIL_TRANSPORT must be one of {', '.join(TRANSPORTS)}"
            )
        port_text = _get(env, "SMTP_PORT") or str(DEFAULT_SMTP_PORT)
        try:
            port = int(port_text)
        except ValueError as exc:
            raise EmailConfigError("SMTP_PORT must be a number") from exc
        return cls(
            transport=transport,
            smtp_host=_get(env, "SMTP_HOST") or DEFAULT_SMTP_HOST,
            smtp_port=port,
            smtp_user=_get(env, "SMTP_USER"),
            smtp_password=env.get("SMTP_PASSWORD") or "",
            sender=_get(env, "EMAIL_FROM") or DEFAULT_FROM,
            reply_to=_get(env, "EMAIL_REPLY_TO"),
            postal_address=_get(env, "EMAIL_POSTAL_ADDRESS"),
            token_secret=env.get("EMAIL_TOKEN_SECRET") or "",
            public_site_url=_get(env, "PUBLIC_SITE_URL").rstrip("/"),
        )

    @property
    def sender_address(self) -> str:
        """The bare address in ``EMAIL_FROM`` (the SMTP envelope sender), or "" when it has none."""
        _, addr = parseaddr(self.sender)
        return addr if "@" in addr else ""

    @property
    def sender_name(self) -> str:
        name, _ = parseaddr(self.sender)
        return name.strip()

    @property
    def sender_domain(self) -> str:
        return self.sender_address.rsplit("@", 1)[-1] if self.sender_address else ""

    @property
    def reply_to_header(self) -> str:
        """``EMAIL_REPLY_TO``, or the ``EMAIL_FROM`` address when it is unset."""
        if self.reply_to:
            return self.reply_to
        if not self.sender_address:
            return ""
        return str(Address(addr_spec=self.sender_address))

    def require_token_secret(self) -> str:
        """``EMAIL_TOKEN_SECRET``, or ``EmailConfigError`` when it is unset or shorter than 32 characters."""
        if len(self.token_secret) < MIN_TOKEN_SECRET_LENGTH:
            raise EmailConfigError(
                f"EMAIL_TOKEN_SECRET must be set to at least {MIN_TOKEN_SECRET_LENGTH} characters"
            )
        return self.token_secret

    def require_public_site_url(self) -> str:
        if not self.public_site_url.startswith(("https://", "http://")):
            raise EmailConfigError(
                "PUBLIC_SITE_URL must be set to the site's https:// address"
            )
        return self.public_site_url
