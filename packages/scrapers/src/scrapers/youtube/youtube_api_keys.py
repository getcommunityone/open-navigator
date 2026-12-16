"""YouTube Data API key pool: rotate keys and set a key aside for the day when its quota runs out (#3563, #716).

Keys come from ``YOUTUBE_API_KEY`` and ``YOUTUBE_API_KEY_1`` .. ``YOUTUBE_API_KEY_20`` (duplicates dropped). When
the API answers ``quotaExceeded`` (or ``dailyLimitExceeded``), the key is set aside until the next midnight Pacific,
when YouTube resets the daily quota, and the caller retries on the next key. The set-aside is kept in a small JSON
state file (``data/cache/youtube_api_key_state.json``) so the loader subprocesses Discover starts skip that key too.
The file holds only variable names and reset times, never a key.

Every quota error is logged at ERROR with the variable name. Once every key is out, each call that would have
reached the API is logged as skipped, so a search is never mistaken for one that found nothing (before this, 1,237
searches came back empty with no warning after the single key ran out).
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from loguru import logger

KEY_ENV = "YOUTUBE_API_KEY"
MAX_NUMBERED_KEYS = 20
STATE_FILE_ENV = "YOUTUBE_API_KEY_STATE_FILE"
_PACIFIC = ZoneInfo("America/Los_Angeles")
# Reasons that mean "this key is done for the day". rateLimitExceeded is a per-second limit: back off, don't set aside.
_QUOTA_REASONS = ("quotaExceeded", "dailyLimitExceeded")


def _default_state_file() -> Path:
    override = (os.getenv(STATE_FILE_ENV) or "").strip()
    if override:
        return Path(override).expanduser()
    try:
        from core_lib.paths import repo_root

        return repo_root(__file__) / "data" / "cache" / "youtube_api_key_state.json"
    except Exception:  # noqa: BLE001 - outside the repo layout, fall back to the working directory
        return Path("data") / "cache" / "youtube_api_key_state.json"


def resolve_youtube_api_key_entries(env: Mapping[str, str] | None = None) -> list[tuple[str, str]]:
    """``[(variable_name, key), ...]``: ``YOUTUBE_API_KEY`` first, then ``_1`` .. ``_20``; blanks and repeats dropped."""
    source = os.environ if env is None else env
    names = [KEY_ENV] + [f"{KEY_ENV}_{i}" for i in range(1, MAX_NUMBERED_KEYS + 1)]
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for name in names:
        key = (source.get(name) or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append((name, key))
    return out


def resolve_youtube_api_keys(env: Mapping[str, str] | None = None) -> list[str]:
    """Every configured YouTube Data API key, in pool order."""
    return [key for _, key in resolve_youtube_api_key_entries(env)]


def next_quota_reset(now: datetime | None = None) -> datetime:
    """The next midnight Pacific (YouTube's daily quota reset), as an aware UTC datetime."""
    current = now or datetime.now(UTC)
    if current.tzinfo is None:
        current = current.replace(tzinfo=UTC)
    local = current.astimezone(_PACIFIC)
    midnight = datetime(local.year, local.month, local.day, tzinfo=_PACIFIC) + timedelta(days=1)
    return midnight.astimezone(UTC)


def _error_reasons(payload: Any) -> list[str]:
    if not isinstance(payload, Mapping):
        return []
    err = payload.get("error")
    if not isinstance(err, Mapping):
        return []
    reasons = [str(e.get("reason") or "") for e in (err.get("errors") or []) if isinstance(e, Mapping)]
    for detail in err.get("details") or []:
        if isinstance(detail, Mapping) and detail.get("reason"):
            reasons.append(str(detail["reason"]))
    return reasons


def is_quota_error(obj: Any) -> bool:
    """True for a YouTube API answer that means the key's daily quota is spent.

    Accepts a decoded JSON error body (``{"error": {"errors": [{"reason": "quotaExceeded"}]}}``), an exception such as
    ``googleapiclient.errors.HttpError``, an httpx-like response, or a plain string.
    """
    if obj is None:
        return False
    if isinstance(obj, Mapping):
        return any(r in _QUOTA_REASONS for r in _error_reasons(obj))
    if hasattr(obj, "json") and hasattr(obj, "status_code"):
        try:
            return is_quota_error(obj.json())
        except Exception:  # noqa: BLE001 - not JSON: fall through to the text
            return any(r in str(getattr(obj, "text", "")) for r in _QUOTA_REASONS)
    text = str(obj)
    if any(r in text for r in _QUOTA_REASONS):
        return True
    content = getattr(obj, "content", None)
    if isinstance(content, (bytes, bytearray)):
        return any(r.encode() in content for r in _QUOTA_REASONS)
    return False


def api_error_summary(payload: Any) -> str:
    """``"403 forbidden: <message>"`` for a YouTube API error body (no key in it), else ``""``."""
    if not isinstance(payload, Mapping) or not isinstance(payload.get("error"), Mapping):
        return ""
    err = payload["error"]
    reasons = ",".join(r for r in _error_reasons(payload) if r) or "error"
    return f"{err.get('code', '')} {reasons}: {str(err.get('message') or '')[:200]}".strip()


class YouTubeKeyPool:
    """Rotating pool of YouTube Data API keys with a per-day set-aside shared through a state file."""

    def __init__(
        self,
        entries: list[tuple[str, str]],
        *,
        state_file: Path | None = None,
        persist: bool = True,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._entries = list(entries)
        self._state_file = state_file if state_file is not None else _default_state_file()
        self._persist = persist
        self._clock = clock
        self._lock = threading.Lock()
        self._local_aside: dict[str, datetime] = {}
        self._search_aside: dict[str, datetime] = {}
        self.skipped_calls = 0

    @classmethod
    def from_env(
        cls,
        preferred: str | None = None,
        *,
        env: Mapping[str, str] | None = None,
        state_file: Path | None = None,
    ) -> YouTubeKeyPool:
        """The env pool. A ``preferred`` key that is not in the env becomes a one-key pool (kept in memory only)."""
        entries = resolve_youtube_api_key_entries(env)
        wanted = (preferred or "").strip()
        if wanted and wanted not in {k for _, k in entries}:
            return cls([("explicit key", wanted)], state_file=state_file, persist=False)
        if wanted:
            # Start with the caller's key, keep the rest for rotation.
            entries = sorted(entries, key=lambda e: e[1] != wanted)
        return cls(entries, state_file=state_file)

    # -- state -----------------------------------------------------------------------------------------------
    def _read_state(self) -> dict[str, datetime]:
        if not self._persist or not self._state_file.is_file():
            return {}
        try:
            raw = json.loads(self._state_file.read_text())
        except Exception:  # noqa: BLE001 - a broken state file must not stop a run
            return {}
        out: dict[str, datetime] = {}
        for name, iso in (raw.get("set_aside_until") or {}).items():
            try:
                out[str(name)] = datetime.fromisoformat(str(iso))
            except ValueError:
                continue
        return out

    def _write_state(self, aside: dict[str, datetime]) -> None:
        if not self._persist:
            return
        try:
            self._state_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._state_file.with_suffix(".tmp")
            tmp.write_text(
                json.dumps({"set_aside_until": {k: v.isoformat() for k, v in sorted(aside.items())}}, indent=1)
            )
            tmp.replace(self._state_file)
        except Exception as exc:  # noqa: BLE001 - the in-memory set-aside still holds for this process
            logger.warning("Could not save the YouTube key state file {}: {}", self._state_file, exc)

    def _aside(self) -> dict[str, datetime]:
        now = self._clock()
        merged = {**self._read_state(), **self._local_aside}
        return {name: until for name, until in merged.items() if until > now}

    # -- pool ------------------------------------------------------------------------------------------------
    @property
    def size(self) -> int:
        return len(self._entries)

    @property
    def has_keys(self) -> bool:
        """At least one key is configured (it may be out of quota for today)."""
        return bool(self._entries)

    def label(self, key: str | None) -> str:
        for name, value in self._entries:
            if value == key:
                return name
        return "unknown key"

    def current(self) -> str | None:
        """The first key not set aside for today, or ``None`` when every key is out."""
        with self._lock:
            aside = self._aside()
            for name, key in self._entries:
                if name not in aside:
                    return key
            return None

    # -- the search allowance (#3689) ------------------------------------------------------------------------
    # ``search.list`` has its own daily allowance, apart from a key's other units. Running it out must never set the
    # whole key aside: that state is shared with every other job on this machine, and channels.list and
    # playlistItems still work. The search set-aside is per key, in this process only.
    def current_for_search(self) -> str | None:
        """The first key that is neither out of quota nor out of searches for today, or ``None``."""
        with self._lock:
            aside = self._aside()
            now = self._clock()
            for name, key in self._entries:
                if name in aside or self._search_aside.get(name, now) > now:
                    continue
                return key
            return None

    def mark_search_exhausted(self, key: str | None, until: datetime | None = None, reason: str = "") -> None:
        """Stop using ``key`` for ``search.list`` until ``until`` (default: the next midnight Pacific)."""
        name = self.label(key)
        when = until or next_quota_reset(self._clock())
        with self._lock:
            self._search_aside[name] = when
        logger.warning(
            "YouTube search allowance spent on {} ({}); no searches on it until {}. Its other calls still work.",
            name, reason or "search limit", when.isoformat(timespec="minutes"),
        )

    def search_reset_time(self) -> datetime | None:
        with self._lock:
            now = self._clock()
            later = [u for u in self._search_aside.values() if u > now]
            return min(later) if later else None

    def available_count(self) -> int:
        with self._lock:
            aside = self._aside()
            return sum(1 for name, _ in self._entries if name not in aside)

    def reset_time(self) -> datetime | None:
        """When the earliest set-aside key comes back."""
        with self._lock:
            aside = self._aside()
            return min(aside.values()) if aside else None

    def mark_exhausted(self, key: str | None, reason: str = "quotaExceeded") -> str | None:
        """Set ``key`` aside until the next midnight Pacific, log it loudly, return the next usable key (or None)."""
        name = self.label(key)
        until = next_quota_reset(self._clock())
        with self._lock:
            self._local_aside[name] = until
            if self._persist and name != "unknown key":
                state = {k: v for k, v in self._read_state().items() if v > self._clock()}
                state[name] = until
                self._write_state(state)
            aside = self._aside()
            left = [k for n, k in self._entries if n not in aside]
        logger.error(
            "YouTube API QUOTA EXCEEDED on {} ({}); set aside until {} (midnight Pacific). {} of {} key(s) left.",
            name,
            reason,
            until.isoformat(timespec="minutes"),
            len(left),
            len(self._entries),
        )
        if not left:
            logger.error(
                "ALL {} YouTube API key(s) are out of quota until {}. API searches are SKIPPED until then, "
                "not empty: re-run those places after the reset.",
                len(self._entries),
                until.isoformat(timespec="minutes"),
            )
        return left[0] if left else None

    def note_skipped(self, what: str) -> None:
        """Log one API call skipped because every key is out (or none is configured)."""
        self.skipped_calls += 1
        if not self._entries:
            logger.error("YouTube API call SKIPPED (no YOUTUBE_API_KEY configured): {}", what)
            return
        reset = self.reset_time()
        logger.error(
            "YouTube API call SKIPPED, all {} key(s) out of quota until {}: {} (skipped so far: {})",
            len(self._entries),
            reset.isoformat(timespec="minutes") if reset else "the next reset",
            what,
            self.skipped_calls,
        )


_DEFAULT_POOL: YouTubeKeyPool | None = None


def default_pool() -> YouTubeKeyPool:
    """One env pool per process."""
    global _DEFAULT_POOL
    if _DEFAULT_POOL is None:
        _DEFAULT_POOL = YouTubeKeyPool.from_env()
    return _DEFAULT_POOL


def youtube_api_key() -> str | None:
    """The first key not set aside for today (``None`` when none is configured or all are out)."""
    return YouTubeKeyPool.from_env().current()
