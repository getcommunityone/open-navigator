"""Quota-free YouTube search fallback for channel discovery via ``yt-dlp`` (``ytsearchN:``) (#5197).

Channel discovery normally searches through the YouTube Data API (``search.list``, 100 units per search) and
VidNavigator (``vidnavigator_search.py``, capped monthly). When neither can search for a place, this module
falls back to ``yt-dlp`` in flat-playlist mode (``extract_flat=True``) and reuses ``meeting_query`` and
``channels_from_videos`` from ``scrapers.youtube.vidnavigator_search``.

No proxy rotation is configured here (``AGENTS.md``, Scraping). ``YTDLP_CHANNEL_SEARCH=0`` disables it, and
``conftest.py`` sets ``YTDLP_CHANNEL_SEARCH=0`` so unit tests never contact YouTube.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import Callable
from typing import Any

from loguru import logger

SWITCH_ENV = "YTDLP_CHANNEL_SEARCH"
DEFAULT_MAX_RESULTS = 15
_MAX_FAILURES_IN_A_ROW = 5

try:
    import yt_dlp
except ImportError:  # pragma: no cover - optional runtime guard
    yt_dlp = None  # type: ignore[assignment]


def _switched_on(value: str | None) -> bool:
    return (value or "1").strip().lower() not in ("0", "false", "no", "off")


def _normalize_entry(entry: dict[str, Any]) -> dict[str, Any]:
    """Map a ``yt-dlp`` flat search entry to the dict shape ``channels_from_videos`` expects."""
    live_status = str(entry.get("live_status") or "").lower()
    url = str(entry.get("url") or "").lower()
    return {
        "id": str(entry.get("id") or ""),
        "title": str(entry.get("title") or ""),
        "channel": str(entry.get("channel") or entry.get("uploader") or ""),
        "channel_id": str(entry.get("channel_id") or ""),
        "channel_url": str(entry.get("channel_url") or entry.get("uploader_url") or ""),
        "is_short": "/shorts/" in url,
        "is_live": live_status == "is_live",
        "is_upcoming": live_status == "is_upcoming",
    }


def _default_extract(query: str, max_results: int) -> dict[str, Any] | None:
    if yt_dlp is None:
        raise RuntimeError("yt-dlp is not installed")
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{max(1, int(max_results))}:{query}", download=False)
    return info if isinstance(info, dict) else None


class YtDlpSearch:
    """Flat ``yt-dlp`` search fallback that stops after repeated failures."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        extractor: Callable[[str, int], dict[str, Any] | None] | None = None,
    ) -> None:
        self.enabled = bool(enabled)
        self._extractor = extractor
        self._failures_in_a_row = 0
        self.stopped_reason: str | None = None
        self.calls = 0

    @classmethod
    def from_env(cls) -> YtDlpSearch:
        return cls(enabled=_switched_on(os.getenv(SWITCH_ENV)))

    def can_search(self) -> bool:
        if not self.enabled or self.stopped_reason is not None:
            return False
        if self._extractor is not None:
            return True
        return yt_dlp is not None

    def _failed(self, query: str, reason: str) -> None:
        self._failures_in_a_row += 1
        logger.warning("yt-dlp channel search failed for {!r}: {}", query, reason)
        if self._failures_in_a_row >= _MAX_FAILURES_IN_A_ROW:
            self.stopped_reason = f"{_MAX_FAILURES_IN_A_ROW} failures in a row ({reason})"
            logger.warning("yt-dlp channel search stopped for this run: {}", self.stopped_reason)

    async def search_videos(self, query: str, *, max_results: int = DEFAULT_MAX_RESULTS) -> list[dict[str, Any]] | None:
        """Return normalized video dicts, or ``None`` if disabled, stopped, or the search failed."""
        if not self.can_search():
            return None
        extract = self._extractor or _default_extract
        self.calls += 1
        try:
            info = await asyncio.to_thread(extract, query, max_results)
        except Exception as exc:  # noqa: BLE001 - network/bot-check/parser failures must not abort discovery
            self._failed(query, f"{type(exc).__name__}: {exc}"[:200])
            return None
        if not isinstance(info, dict):
            self._failed(query, "empty or non-dict yt-dlp response")
            return None
        self._failures_in_a_row = 0
        raw_entries = info.get("entries") or []
        return [_normalize_entry(entry) for entry in raw_entries if isinstance(entry, dict)]
