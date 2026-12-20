"""YouTube search through VidNavigator, run alongside the YouTube Data API search in channel discovery (#4887).

The YouTube Data API's ``search.list`` costs 100 of a key's 10,000 daily units, so a key gets about 100 searches a day
(#3689). VidNavigator, our sponsor, has a YouTube search: ``POST /v1/youtube/search`` with ``analyze: false`` returns
YouTube's own listing of videos, each with its channel, for 0.005 credits per 20 results. Discovery searches for a
place's meeting videos there and groups the hits by channel. Every candidate still goes through the same acceptance
gate as a Google hit.

Spend is capped per VidNavigator billing period (it starts on the 25th) so search can't use the credits the speaker
reads (``/extract``) need: ``VIDNAVIGATOR_SEARCH_MONTHLY_CREDITS``, default 20 (about 4,000 searches). The spend is
kept in ``data/cache/vidnavigator_search_state.json``, which holds no key. ``VIDNAVIGATOR_SEARCH=0`` turns it off.

Owner, 2026-12-20: run it in parallel with the Google search and use both. Decision and cost:
``web_docs/docs/development/vidnavigator-youtube-search.md``.
"""

from __future__ import annotations

import fcntl
import json
import math
import os
import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

API_URL = "https://api.vidnavigator.com/v1/youtube/search"
KEY_ENV = "VIDNAVIGATOR_API_KEY"
SWITCH_ENV = "VIDNAVIGATOR_SEARCH"
CAP_ENV = "VIDNAVIGATOR_SEARCH_MONTHLY_CREDITS"
STATE_FILE_ENV = "VIDNAVIGATOR_SEARCH_STATE_FILE"
DEFAULT_MONTHLY_CREDITS = 20.0
#: VidNavigator's credits reset on this day of the month (account page, 2026-12-16).
BILLING_DAY = 25
#: Listing mode: 1 residential request per 30 videos returned (minimum 1), and 200 residential requests per credit.
_VIDEOS_PER_REQUEST = 30
_REQUESTS_PER_CREDIT = 200
#: A trailing "(Handle)" VidNavigator appends to the channel name: "City of Tuscaloosa (TuscaloosaCity)".
_TRAILING_HANDLE = re.compile(r"\s*\(([A-Za-z0-9_.-]{5,})\)\s*$")


def billing_period_start(today: date) -> date:
    """The day the current VidNavigator billing period began: the 25th of this month or of the month before."""
    if today.day >= BILLING_DAY:
        return today.replace(day=BILLING_DAY)
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return date(year, month, BILLING_DAY)


def estimated_credits(videos_returned: int) -> float:
    """Credits a listing call costs when the answer carries no usage block."""
    requests = max(1, math.ceil(max(videos_returned, 0) / _VIDEOS_PER_REQUEST))
    return requests / _REQUESTS_PER_CREDIT


def channel_title(name: str) -> str:
    """The channel's name without the "(Handle)" VidNavigator appends; "City of X (AL)" keeps its "(AL)"."""
    return _TRAILING_HANDLE.sub("", name or "").strip()


def _default_state_file() -> Path:
    override = (os.getenv(STATE_FILE_ENV) or "").strip()
    if override:
        return Path(override).expanduser()
    try:
        from core_lib.paths import repo_root

        return repo_root(__file__) / "data" / "cache" / "vidnavigator_search_state.json"
    except Exception:  # noqa: BLE001 - outside the repo layout, fall back to the working directory
        return Path("data") / "cache" / "vidnavigator_search_state.json"


def _switched_on(value: str | None) -> bool:
    return (value or "1").strip().lower() not in ("0", "false", "no", "off")


class VidNavigatorSearch:
    """VidNavigator YouTube search with a per-period credit cap shared by every process on this machine."""

    def __init__(
        self,
        api_key: str | None,
        *,
        monthly_credits: float = DEFAULT_MONTHLY_CREDITS,
        state_file: Path | None = None,
        client: httpx.AsyncClient | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.api_key = (api_key or "").strip() or None
        self.monthly_credits = max(0.0, float(monthly_credits))
        self.state_file = state_file or _default_state_file()
        self._client = client
        self._today = today
        self._cap_logged = False
        self.calls = 0
        self.failures = 0

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, **kwargs: Any) -> VidNavigatorSearch:
        """Built from ``VIDNAVIGATOR_API_KEY``; no key, or ``VIDNAVIGATOR_SEARCH=0``, gives a client that never searches."""
        source = os.environ if env is None else env
        key = source.get(KEY_ENV) if _switched_on(source.get(SWITCH_ENV)) else None
        try:
            cap = float(source.get(CAP_ENV) or DEFAULT_MONTHLY_CREDITS)
        except ValueError:
            logger.warning("{} is not a number; using {}", CAP_ENV, DEFAULT_MONTHLY_CREDITS)
            cap = DEFAULT_MONTHLY_CREDITS
        return cls(key, monthly_credits=cap, **kwargs)

    @property
    def enabled(self) -> bool:
        return self.api_key is not None

    # --- spend --------------------------------------------------------------------------------------------------

    def _period(self) -> str:
        return billing_period_start(self._today()).isoformat()

    def _read_spend(self) -> dict[str, Any]:
        try:
            data = json.loads(self.state_file.read_text())
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict) or data.get("period_start") != self._period():
            return {"period_start": self._period(), "credits": 0.0, "calls": 0}
        return data

    def spent(self) -> float:
        """Credits search has spent in the current billing period."""
        return float(self._read_spend().get("credits") or 0.0)

    def _add_spend(self, credits: float) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_file, "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)  # several loader processes share one cap
            fh.seek(0)
            try:
                data = json.loads(fh.read() or "{}")
            except ValueError:
                data = {}
            if not isinstance(data, dict) or data.get("period_start") != self._period():
                data = {"period_start": self._period(), "credits": 0.0, "calls": 0}
            data["credits"] = round(float(data.get("credits") or 0.0) + credits, 6)
            data["calls"] = int(data.get("calls") or 0) + 1
            fh.seek(0)
            fh.truncate()
            fh.write(json.dumps(data, indent=1))

    def can_search(self) -> bool:
        """True while a key is set and this period's spend is under the cap."""
        if not self.enabled:
            return False
        if self.spent() + estimated_credits(1) <= self.monthly_credits:
            return True
        if not self._cap_logged:
            self._cap_logged = True
            logger.warning(
                "VidNavigator search stopped: {:.3f} of {:.2f} credits spent since {} ({}); it resumes on the 25th",
                self.spent(), self.monthly_credits, self._period(), CAP_ENV,
            )
        return False

    # --- search -------------------------------------------------------------------------------------------------

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=60.0, headers={"User-Agent": USER_AGENT})
        return self._client

    async def search_videos(self, query: str, max_results: int = 20) -> list[dict[str, Any]] | None:
        """YouTube's own listing of videos for ``query``; ``None`` when no search ran (off, capped or failed).

        An empty list means VidNavigator searched and YouTube had nothing. A failure is never reported as that.
        """
        if not self.can_search():
            return None
        body = {
            "query": query[:500],
            "analyze": False,
            "type": "videos",
            "max_results": max(1, min(int(max_results), 100)),
            "include_usage": True,
        }
        self.calls += 1
        try:
            response = await self._http().post(API_URL, json=body, headers={"X-API-Key": self.api_key or ""})
        except httpx.HTTPError as exc:
            self.failures += 1
            logger.error("VidNavigator search for {!r} failed: {}", query, type(exc).__name__)
            return None
        try:
            data = response.json()
        except ValueError:
            data = None
        if response.status_code != 200 or not isinstance(data, dict) or data.get("status") != "success":
            self.failures += 1
            error = data.get("error") if isinstance(data, dict) else None
            logger.error(
                "VidNavigator search for {!r} answered HTTP {}{}",
                query, response.status_code, f": {error}" if error else "",
            )
            return None
        results = (data.get("data") or {}).get("results") or []
        results = [r for r in results if isinstance(r, dict)]
        usage = data.get("usage") or (data.get("data") or {}).get("usage") or {}
        credits = usage.get("total_credits") if isinstance(usage, dict) else None
        self._add_spend(float(credits) if isinstance(credits, (int, float)) else estimated_credits(len(results)))
        return results

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def channels_from_videos(videos: list[dict[str, Any]], *, limit: int = 5) -> list[dict[str, Any]]:
    """Group video hits by channel, most hits first: ``channel_id``, ``channel_title``, ``vidnavigator_hits`` and more.

    Shorts and live or upcoming streams are left out: a government's meeting archive is its regular videos.
    """
    by_id: dict[str, dict[str, Any]] = {}
    for video in videos:
        if video.get("is_short") or video.get("is_upcoming"):
            continue
        cid = str(video.get("channel_id") or "").strip()
        if not cid.startswith("UC"):
            continue
        entry = by_id.get(cid)
        if entry is None:
            entry = by_id[cid] = {
                "channel_id": cid,
                "channel_url": f"https://www.youtube.com/channel/{cid}",
                "channel_title": channel_title(str(video.get("channel") or "")),
                "channel_handle_url": str(video.get("channel_url") or ""),
                "vidnavigator_hits": 0,
                "sample_video_titles": [],
            }
        entry["vidnavigator_hits"] += 1
        if len(entry["sample_video_titles"]) < 3 and video.get("title"):
            entry["sample_video_titles"].append(str(video["title"])[:200])
    ranked = sorted(by_id.values(), key=lambda c: -c["vidnavigator_hits"])
    return ranked[:limit]


def meeting_query(name: str, state_code: str, *, is_county: bool) -> str:
    """The search words for a place's meeting videos: "Tuscaloosa AL city council meeting"."""
    plain = re.sub(r"\s+county$", "", (name or "").strip(), flags=re.IGNORECASE)
    body = f"{plain} County {state_code} commission meeting" if is_county else f"{plain} {state_code} council meeting"
    return re.sub(r"\s+", " ", body).strip()

