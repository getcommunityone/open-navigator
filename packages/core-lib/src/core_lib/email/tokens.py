"""Signed unsubscribe tokens (#3576).

A token is an HMAC-SHA256 signature, made with ``EMAIL_TOKEN_SECRET``, over the user id, the scope (``place``,
``topic`` or ``all``) and the place or topic key. Shape: ``<payload>.<signature>``, both base64url without padding,
where the payload is ``1:<user_id>:<scope>:<target key>`` (``1`` is the format version; the key is empty for ``all``).

* It holds no email address.
* It never expires: CAN-SPAM requires an unsubscribe link to work for at least 30 days, and a link that stops working
  is worse than one that keeps working.
* It is checked with ``hmac.compare_digest`` (constant time). Any changed byte makes it invalid.

A token is a credential for one reader's email settings: never log it, put it in a span or send it to GA.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
from dataclasses import dataclass
from typing import Literal

Scope = Literal["place", "topic", "all"]
SCOPES: tuple[str, ...] = ("place", "topic", "all")
VERSION = "1"
MAX_TOKEN_LENGTH = 600
MAX_TARGET_LENGTH = 200
# Domain separation: a signature made for anything else with the same secret never passes as an unsubscribe token.
_CONTEXT = b"open-navigator/email-unsubscribe\n"


@dataclass(frozen=True)
class UnsubscribeClaim:
    """What a valid token stops: one place's weekly email, one topic's alerts, or all email."""

    user_id: int
    scope: Scope
    target: str | None  # place: jurisdiction_id; topic: topic slug; all: None


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _signature(payload: bytes, secret: str) -> bytes:
    return hmac.new(secret.encode("utf-8"), _CONTEXT + payload, hashlib.sha256).digest()


def make_token(user_id: int, scope: Scope, target: str | None, *, secret: str) -> str:
    """A token that stops ``scope`` (``target`` for place and topic, None for all) for ``user_id``."""
    if not secret:
        raise ValueError("an unsubscribe token needs EMAIL_TOKEN_SECRET")
    if not isinstance(user_id, int) or isinstance(user_id, bool) or user_id <= 0:
        raise ValueError("user_id must be a positive integer")
    if scope not in SCOPES:
        raise ValueError(f"scope must be one of {', '.join(SCOPES)}")
    key = (target or "").strip()
    if scope == "all":
        if key:
            raise ValueError("scope 'all' takes no target")
    elif not key or len(key) > MAX_TARGET_LENGTH:
        raise ValueError(
            f"scope '{scope}' needs a target key of 1 to {MAX_TARGET_LENGTH} characters"
        )
    payload = f"{VERSION}:{user_id}:{scope}:{key}".encode()
    return f"{_b64(payload)}.{_b64(_signature(payload, secret))}"


def read_token(token: str | None, *, secret: str) -> UnsubscribeClaim | None:
    """The claim in ``token``, or None when it is missing, malformed, signed with another key or altered."""
    if not secret:
        raise ValueError("reading an unsubscribe token needs EMAIL_TOKEN_SECRET")
    if not token or len(token) > MAX_TOKEN_LENGTH or token.count(".") != 1:
        return None
    payload_b64, sig_b64 = token.split(".")
    try:
        payload = _unb64(payload_b64)
        signature = _unb64(sig_b64)
    except (binascii.Error, ValueError):
        return None
    # Re-encoding must give back the same text, so two spellings of one token (padding bits) can't both pass.
    if _b64(payload) != payload_b64 or _b64(signature) != sig_b64:
        return None
    if not hmac.compare_digest(signature, _signature(payload, secret)):
        return None
    try:
        version, user_text, scope, key = payload.decode("utf-8").split(":", 3)
    except (UnicodeDecodeError, ValueError):
        return None
    if (
        version != VERSION
        or scope not in SCOPES
        or not (user_text.isascii() and user_text.isdigit())
    ):
        return None
    user_id = int(user_text)
    if user_id <= 0:
        return None
    if scope == "all":
        return (
            UnsubscribeClaim(user_id=user_id, scope="all", target=None)
            if not key
            else None
        )
    if not key or len(key) > MAX_TARGET_LENGTH:
        return None
    return UnsubscribeClaim(user_id=user_id, scope=scope, target=key)  # type: ignore[arg-type]
