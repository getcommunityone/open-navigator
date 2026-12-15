"""One order for every Gemini API key: free keys first each day, then paid ones (#3127).

Keys are ``GEMINI_API_KEY_1..10`` in the environment. ``GEMINI_KEY_TIER_n`` tags a key ``free`` or ``paid``; a key
with no tag counts as ``paid``. :func:`ordered_keys` lists the free keys then the paid ones, each group in number
order. A key that has run out is set aside with :func:`mark_exhausted` until a time, and the set-aside is kept in
``data/cache/gemini_key_state.json`` so separate processes on the same day agree. :func:`available_keys` is the
ordered list without the keys set aside.

Only key names (``GEMINI_API_KEY_3``) are ever stored, logged or returned for display. A key's value is read from
the environment when :attr:`KeyRef.value` is used, and never lands in a file or a log line.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from loguru import logger

#: Kept for callers that import it; no longer a cap (#3592): every GEMINI_API_KEY_<n> that is set is used.
KEY_COUNT = 10
_KEY_NAME = re.compile(r"^GEMINI_API_KEY_(\d+)$")
PACIFIC = ZoneInfo("America/Los_Angeles")
STATE_FILE_ENV = "GEMINI_KEY_STATE_FILE"

#: Why a key was set aside.
REASON_DAILY = "daily_quota"
REASON_CREDIT = "no_credit"

_LOCK = threading.Lock()
#: Set-asides made in this process, so a state file that cannot be written still holds for the run.
_MEMORY: dict[str, dict[str, str]] = {}


@dataclass(frozen=True)
class KeyRef:
    """A key by name and tier. The value is read from the environment only when asked for."""

    name: str
    tier: str  # "free" or "paid"

    @property
    def value(self) -> str:
        return (os.environ.get(self.name) or "").strip().strip('"').strip("'")


def _tier(raw: str | None) -> str:
    return "free" if (raw or "").strip().lower() == "free" else "paid"


def configured_key_numbers() -> list[int]:
    """Every n with ``GEMINI_API_KEY_<n>`` set and not blank, in number order (no upper limit, #3592)."""
    nums = []
    for name, value in os.environ.items():
        m = _KEY_NAME.match(name)
        if m and (value or "").strip():
            nums.append(int(m.group(1)))
    return sorted(set(nums))


def ordered_keys() -> list[KeyRef]:
    """Configured keys, ``free`` first then ``paid`` (untagged counts as paid), each in number order."""
    refs = []
    for i in configured_key_numbers():
        name = f"GEMINI_API_KEY_{i}"
        if (os.environ.get(name) or "").strip():
            refs.append(KeyRef(name, _tier(os.environ.get(f"GEMINI_KEY_TIER_{i}"))))
    return [
        *(r for r in refs if r.tier == "free"),
        *(r for r in refs if r.tier == "paid"),
    ]


def next_reset(now: datetime) -> datetime:
    """The next midnight America/Los_Angeles after ``now``, when the daily free quota resets."""
    local = now.astimezone(PACIFIC) if now.tzinfo else now.replace(tzinfo=PACIFIC)
    midnight = datetime(local.year, local.month, local.day, tzinfo=PACIFIC) + timedelta(
        days=1
    )
    # Rebuild from the date so a daylight-saving change never shifts the hour.
    return datetime(midnight.year, midnight.month, midnight.day, tzinfo=PACIFIC)


def classify_failure(status: int | None, body: str) -> str | None:
    """What a failed call says about the key: ``daily_quota``, ``no_credit``, ``per_minute`` or ``None``.

    A 402, or a 429 that mentions credit, is ``no_credit``. A 429 (``RESOURCE_EXHAUSTED``) naming a per-day quota
    is ``daily_quota``; one naming only a per-minute quota is ``per_minute``; one that names only the free tier is
    taken as daily. Any other 429 is ``per_minute``, which waits and retries the same key.
    """
    text = (body or "").lower()
    if status == 402 or "prepayment" in text or "prepaid" in text:
        return REASON_CREDIT
    if status != 429 and "resource_exhausted" not in text:
        return None
    if "credit" in text:
        return REASON_CREDIT
    squeezed = text.replace(" ", "").replace("_", "").replace("-", "")
    if "perday" in squeezed:
        return REASON_DAILY
    if "perminute" in squeezed:
        return "per_minute"
    if "freetier" in squeezed:
        return REASON_DAILY
    return "per_minute"


def state_path() -> Path:
    override = (os.environ.get(STATE_FILE_ENV) or "").strip()
    if override:
        return Path(override).expanduser()
    from llm.usage.calls import _REPO_ROOT, _main_checkout_root

    return _main_checkout_root(_REPO_ROOT) / "data" / "cache" / "gemini_key_state.json"


def _read_state() -> dict[str, dict[str, str]]:
    """The state file's entries; a missing, unreadable or corrupt file is an empty state."""
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    keys = data.get("keys") if isinstance(data, dict) else None
    if not isinstance(keys, dict):
        return {}
    return {
        str(name): {
            "reason": str(v.get("reason", "")),
            "until": str(v.get("until", "")),
        }
        for name, v in keys.items()
        if isinstance(v, dict)
    }


def _write_state(entries: dict[str, dict[str, str]]) -> None:
    """Write to a temp file and ``os.replace`` it, so a second process never reads half a file."""
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(
        dir=path.parent, prefix=".gemini_key_state.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"keys": entries}, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _until(entry: dict[str, str]) -> datetime | None:
    try:
        when = datetime.fromisoformat(entry["until"])
    except (KeyError, ValueError):
        return None
    return when if when.tzinfo else when.replace(tzinfo=PACIFIC)


def mark_exhausted(name: str, until: datetime, reason: str) -> None:
    """Set key ``name`` aside until ``until`` (a timezone-aware time). Records the name, reason and time only."""
    entry = {"reason": reason, "until": until.isoformat()}
    with _LOCK:
        _MEMORY[name] = entry
        try:
            entries = _read_state()
            entries[name] = entry
            _write_state(entries)
        except OSError as err:
            logger.warning(
                "Gemini key state not saved ({}); {} is set aside for this run only",
                err,
                name,
            )
    logger.warning(
        "{} set aside until {} ({})",
        name,
        until.astimezone(PACIFIC).strftime("%Y-%m-%d %H:%M %Z"),
        reason,
    )


def set_aside(now: datetime | None = None) -> dict[str, dict[str, str]]:
    """Keys currently set aside (state file plus this process), by name, with reason and until."""
    now = now or datetime.now(PACIFIC)
    merged = {**_read_state(), **_MEMORY}
    out = {}
    for name, entry in merged.items():
        until = _until(entry)
        if until is not None and until > now:
            out[name] = entry
    return out


def available_keys(now: datetime | None = None) -> list[KeyRef]:
    """:func:`ordered_keys` without the keys set aside at ``now``."""
    aside = set_aside(now)
    return [k for k in ordered_keys() if k.name not in aside]


def set_aside_for_failure(
    name: str, status: int | None, body: str, now: datetime | None = None
) -> str | None:
    """Set key ``name`` aside if the failure says it has run out. Returns the reason, or ``None`` if the key stays."""
    kind = classify_failure(status, body)
    if kind not in (REASON_DAILY, REASON_CREDIT):
        return None
    # Credit never comes back on its own, but a top-up is the owner's: hold it until the next reset, then look again.
    mark_exhausted(name, next_reset(now or datetime.now(PACIFIC)), kind)
    return kind


def all_set_aside_message(now: datetime | None = None) -> str:
    """One plain line for when no key is left: which keys, why, and until when."""
    aside = set_aside(now)
    if not aside:
        return "No Gemini API key is configured (GEMINI_API_KEY_1..10)."
    parts = [
        f"{n} ({e['reason']}, until {e['until']})" for n, e in sorted(aside.items())
    ]
    return "Every Gemini key is set aside: " + "; ".join(parts) + "."


def reset_for_tests() -> None:  # pragma: no cover - test helper
    _MEMORY.clear()
