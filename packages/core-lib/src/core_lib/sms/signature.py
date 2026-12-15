"""Checking Twilio's ``X-Twilio-Signature`` on an incoming request (#3783).

Twilio signs the full request URL followed by every POST parameter, sorted by name, each name directly followed by its
value, with HMAC-SHA1 under the account's auth token, then base64. The incoming route refuses a request whose header
doesn't match. https://www.twilio.com/docs/usage/security#validating-requests
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Iterable, Mapping


def _pairs(
    params: Mapping[str, str] | Iterable[tuple[str, str]],
) -> list[tuple[str, str]]:
    items = params.items() if isinstance(params, Mapping) else params
    return sorted((str(k), str(v)) for k, v in items)


def compute_signature(
    auth_token: str, url: str, params: Mapping[str, str] | Iterable[tuple[str, str]]
) -> str:
    payload = url + "".join(k + v for k, v in _pairs(params))
    digest = hmac.new(
        auth_token.encode("utf-8"), payload.encode("utf-8"), hashlib.sha1
    ).digest()
    return base64.b64encode(digest).decode("ascii")


def is_valid_signature(
    auth_token: str,
    url: str,
    params: Mapping[str, str] | Iterable[tuple[str, str]],
    signature: str | None,
) -> bool:
    """True only when ``signature`` matches; False when the token or the header is missing."""
    if not auth_token or not signature:
        return False
    expected = compute_signature(auth_token, url, params)
    return hmac.compare_digest(expected, signature.strip())
