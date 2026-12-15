"""Why a Gemini call failed, and what a call cost, by key tier (#3412).

Every failure in the meeting-read batch gets one class, so the batch knows whether to wait, retry, switch key or
stop, and the progress file says why a meeting was skipped:

``free_daily_quota``  429 naming a per-day or free-tier quota: switch to the next free key, or stop until the reset.
``per_minute_quota``  429 naming only a per-minute quota: wait and retry the same key.
``unavailable``       a server-side transient (HTTP 5xx, or an interaction that ended ``failed`` with code
                      ``UNAVAILABLE``): retried with backoff.
``refused``           any other 4xx: the request is wrong, retrying will not help.
``no_key``            the named key is not in the environment: stop before any meeting is marked failed.
``media``             the recording could not be downloaded, cut or uploaded.

Quota wording is read by :func:`llm.gemini.keys.classify_failure` (#3127); this module maps its answer onto the
batch's classes. Cost: a call on a free-tier Gemini key is billed $0 though its list price is not (:func:`billed_usd`).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from llm.gemini import keys as key_state

FREE_DAILY_QUOTA = "free_daily_quota"
PER_MINUTE_QUOTA = "per_minute_quota"
UNAVAILABLE = "unavailable"
REFUSED = "refused"
NO_KEY = "no_key"
MEDIA = "media"
CLASSES = (FREE_DAILY_QUOTA, PER_MINUTE_QUOTA, UNAVAILABLE, REFUSED, NO_KEY, MEDIA)

#: ``errors[0].code`` values of a failed interaction that are the server's fault, not the request's.
TRANSIENT_CODES = frozenset(
    {"UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED", "UNKNOWN", "ABORTED"}
)

#: Retries for an ``unavailable`` failure, and the wait before each (seconds).
UNAVAILABLE_RETRIES = 3
UNAVAILABLE_BACKOFF_SECONDS = (10, 30, 90)

#: Requests a day the free tier allows, the default for ``--cap-free-requests`` (override with the environment).
#: Set from the AI Studio rate-limit page for the flash-lite models; check it there before relying on it.
FREE_DAILY_REQUESTS = int(os.environ.get("GEMINI_FREE_DAILY_REQUESTS") or 500)


def classify_http(status: int | None, body: str) -> str:
    """The class of a non-200 Gemini response."""
    kind = key_state.classify_failure(status, body)
    if kind == key_state.REASON_DAILY:
        return FREE_DAILY_QUOTA
    if kind == "per_minute":
        return PER_MINUTE_QUOTA
    if kind == key_state.REASON_CREDIT:
        return REFUSED  # a paid key out of credit: waiting or retrying does not help
    if status is not None and status >= 500:
        return UNAVAILABLE
    text = (body or "").lower()
    if '"unavailable"' in text or "status: unavailable" in text:
        return UNAVAILABLE
    return REFUSED


def classify_ended(state: dict[str, Any]) -> str | None:
    """The class of an interaction that ended ``failed`` (its saved ``-ended.json``), or ``None`` if it did not fail.

    A ``failed`` state reports ``errors[0].code`` (``UNAVAILABLE`` for a server transient) and no usage."""
    if not isinstance(state, dict) or state.get("status") != "failed":
        return None
    errors = state.get("errors") or [{}]
    first = errors[0] if isinstance(errors[0], dict) else {}
    code = str(first.get("code") or "").upper()
    if code in TRANSIENT_CODES:
        return UNAVAILABLE
    if code == "RESOURCE_EXHAUSTED":
        return classify_http(429, json.dumps(errors))
    return REFUSED


_NUMBER = re.compile(r"(\d+)$")


def tier_of(name: str) -> str:
    """``free`` or ``paid`` for a key name such as ``GEMINI_API_KEY_8``; an untagged or unknown key is ``paid``."""
    m = _NUMBER.search(name or "")
    return (
        key_state._tier(os.environ.get(f"GEMINI_KEY_TIER_{m.group(1)}"))
        if m
        else "paid"
    )


def billed_usd(list_usd: float | None, tier: str | None) -> float | None:
    """What a Gemini call is billed: $0 on a free-tier key, the list price on a paid key (or any untagged one)."""
    if list_usd is None:
        return None
    return 0.0 if tier == "free" else list_usd


def next_key(current: str, *, allow_paid: bool) -> key_state.KeyRef | None:
    """The next key to use once ``current`` has run out: a free key not set aside, else a paid one if allowed."""
    for ref in key_state.available_keys():
        if ref.name != current and (ref.tier == "free" or allow_paid):
            return ref
    return None


def resume_message(now: Any = None) -> str:
    """The plain stop line: when the free quota comes back (midnight Pacific)."""
    from datetime import datetime

    reset = key_state.next_reset(now or datetime.now(key_state.PACIFIC))
    return f"free quota used; resumes after {reset.strftime('%Y-%m-%d %H:%M %Z')}"


def load_env() -> None:
    """Load ``.env`` the way the other package CLIs do (``python-dotenv``), then the main checkout's, so a worktree
    finds the key file too. Variables already set in the environment win. ``LLM_SKIP_DOTENV=1`` skips it (tests)."""
    if (os.environ.get("LLM_SKIP_DOTENV") or "").strip() in ("1", "true", "yes"):
        return
    try:
        from dotenv import find_dotenv, load_dotenv
    except (
        ImportError
    ):  # pragma: no cover - python-dotenv is a dependency of the workspace
        return
    load_dotenv(find_dotenv(usecwd=True))
    from llm.usage.calls import _REPO_ROOT, _main_checkout_root

    main_env = Path(_main_checkout_root(_REPO_ROOT)) / ".env"
    if main_env.is_file():
        load_dotenv(main_env)
