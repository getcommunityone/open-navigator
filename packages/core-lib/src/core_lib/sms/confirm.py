"""Confirming a reader's number with a texted code (#3783).

* ``normalize_us_phone(text)`` turns what a reader typed into E.164, or ``None``. Only US numbers (+1): the sender is a
  US 10DLC number registered for A2P messaging, so we text US numbers only (decision, cloud worker 8, 2026-12-16).
* ``new_code()`` is a random 6-digit code (``secrets``).
* ``code_hash(secret, user_id, phone, code)`` is the HMAC-SHA256 we store instead of the code. It is bound to the
  reader and the number, so a code sent to one number can't confirm another.
* ``codes_match`` compares in constant time.
* ``code_text(code)`` is the confirm text; like every text we send, it says how to stop.

Never log a number or a code.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

CODE_LENGTH = 6
CODE_TTL_MINUTES = 10
MAX_CONFIRM_ATTEMPTS = 5
RESEND_AFTER_SECONDS = 60
# Codes one account may have texted in a UTC day, to any numbers (so one account can't text many strangers).
MAX_CODES_PER_DAY = 5

_NOT_DIGIT = re.compile(r"[^\d]")
_ALLOWED = re.compile(r"^[\d\s().+\-]+$")


def normalize_us_phone(text: str | None) -> str | None:
    """``"(205) 555-0100"``, ``"205.555.0100"``, ``"1 205 555 0100"`` or ``"+12055550100"`` → ``"+12055550100"``.

    ``None`` for anything else: letters, another country code, the wrong number of digits, or an area or exchange code
    that starts with 0 or 1 (not a dialable US number under the North American Numbering Plan).
    """
    raw = (text or "").strip()
    if not raw or not _ALLOWED.match(raw) or raw.count("+") > 1:
        return None
    if "+" in raw and not raw.startswith("+"):
        return None
    digits = _NOT_DIGIT.sub("", raw)
    if raw.startswith("+") and not digits.startswith("1"):
        return None
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return None
    if digits[0] in "01" or digits[3] in "01":
        return None
    return f"+1{digits}"


def new_code() -> str:
    return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"


def code_hash(secret: str, user_id: int, phone_e164: str, code: str) -> str:
    if not secret:
        raise ValueError("a secret is needed to hash a confirm code")
    message = f"{user_id}:{phone_e164}:{code}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def codes_match(expected_hash: str | None, given_hash: str) -> bool:
    return bool(expected_hash) and hmac.compare_digest(expected_hash, given_hash)


def code_text(code: str) -> str:
    return (
        f"CommunityOne Navigator: your code is {code}. It expires in {CODE_TTL_MINUTES} minutes. "
        "Reply STOP to stop texts, HELP for help."
    )
