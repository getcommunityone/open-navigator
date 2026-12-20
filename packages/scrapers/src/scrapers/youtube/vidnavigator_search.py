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
import hashlib
import json
import math
import os
import re
import tempfile
import time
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
#: A query answered this recently is served from the cache, free: the loader searches a place again on a later run
#: when its Google search was skipped, and VidNavigator's answer for it needn't be bought twice (#4887 review).
#: Matches the loader's recheck window (``DEFAULT_RECHECK_AFTER_DAYS``).
CACHE_DAYS = 60
#: These answers mean the key or the account can't search: stop for the rest of the run.
_STOP_STATUSES = (401, 402, 403)
#: Failures in a row that stop the search for the rest of the run.
_MAX_FAILURES_IN_A_ROW = 5
#: The fields kept in the cache; the rest of a result isn't read.
_CACHED_FIELDS = ("id", "title", "channel", "channel_id", "channel_url", "is_short", "is_live", "is_upcoming")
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
        cache_dir: Path | None = None,
        cache_days: int = CACHE_DAYS,
        client: httpx.AsyncClient | None = None,
        today: Callable[[], date] = date.today,
    ) -> None:
        self.api_key = (api_key or "").strip() or None
        self.monthly_credits = max(0.0, float(monthly_credits))
        self.state_file = state_file or _default_state_file()
        self.cache_dir = cache_dir or self.state_file.parent / "vidnavigator_search_cache"
        self.cache_days = max(0, int(cache_days))
        self._client = client
        self._today = today
        self._cap_logged = False
        self.stopped_reason: str | None = None
        self._failures_in_a_row = 0
        self.calls = 0
        self.failures = 0
        self.cache_hits = 0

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
        """Add a charge to the period's spend; written whole (temp file, then rename) under a lock shared by processes.

        A failure to write is logged and never raised: the call was already paid for, and its results still count.
        """
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            lock_path = self.state_file.with_name(self.state_file.name + ".lock")
            with open(lock_path, "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)  # several loader processes share one cap
                data = self._read_spend()
                data["credits"] = round(float(data.get("credits") or 0.0) + credits, 6)
                data["calls"] = int(data.get("calls") or 0) + 1
                fd, tmp = tempfile.mkstemp(dir=self.state_file.parent, prefix=".vidnavigator_search_state.")
                with os.fdopen(fd, "w") as fh:
                    fh.write(json.dumps(data, indent=1))
                os.replace(tmp, self.state_file)
        except OSError as exc:
            logger.error("Could not record {:.3f} VidNavigator credits in {}: {}", credits, self.state_file, exc)

    def can_search(self) -> bool:
        """True while a key is set, the run hasn't stopped the search, and this period's spend is under the cap."""
        if not self.enabled or self.stopped_reason:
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

    def _cache_path(self, query: str, max_results: int) -> Path:
        digest = hashlib.sha1(f"{query.strip().lower()}|{max_results}".encode()).hexdigest()[:20]
        return self.cache_dir / f"{digest}.json"

    def _cached(self, query: str, max_results: int) -> list[dict[str, Any]] | None:
        path = self._cache_path(query, max_results)
        try:
            if time.time() - path.stat().st_mtime > self.cache_days * 86400:
                return None
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        results = data.get("results") if isinstance(data, dict) else None
        return [r for r in results if isinstance(r, dict)] if isinstance(results, list) else None

    def _store(self, query: str, max_results: int, results: list[dict[str, Any]]) -> None:
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            kept = [{k: r[k] for k in _CACHED_FIELDS if k in r} for r in results]
            path = self._cache_path(query, max_results)
            fd, tmp = tempfile.mkstemp(dir=self.cache_dir, prefix=".tmp.")
            with os.fdopen(fd, "w") as fh:
                fh.write(json.dumps({"query": query, "results": kept}))
            os.replace(tmp, path)
        except OSError as exc:
            logger.warning("Could not cache the VidNavigator answer for {!r}: {}", query, exc)

    def _failed(self, query: str, status: int | None, detail: str) -> None:
        self.failures += 1
        self._failures_in_a_row += 1
        logger.error("VidNavigator search for {!r} failed: {}", query, detail)
        if status in _STOP_STATUSES:
            self.stopped_reason = f"HTTP {status}"
        elif self._failures_in_a_row >= _MAX_FAILURES_IN_A_ROW:
            self.stopped_reason = f"{self._failures_in_a_row} failures in a row"
        if self.stopped_reason:
            logger.warning("VidNavigator search stopped for this run: {}", self.stopped_reason)

    async def search_videos(self, query: str, max_results: int = 20) -> list[dict[str, Any]] | None:
        """YouTube's own listing of videos for ``query``; ``None`` when no search ran (off, capped or failed).

        An empty list means VidNavigator searched and YouTube had nothing. A failure is never reported as that.
        A query answered in the last ``cache_days`` days comes from the cache and costs nothing.
        """
        if not self.enabled or self.stopped_reason:
            return None
        max_results = max(1, min(int(max_results), 100))
        cached = self._cached(query, max_results)
        if cached is not None:
            self.cache_hits += 1
            return cached
        if not self.can_search():
            return None
        body = {
            "query": query[:500],
            "analyze": False,
            "type": "videos",
            "max_results": max_results,
            "include_usage": True,
        }
        self.calls += 1
        try:
            response = await self._http().post(API_URL, json=body, headers={"X-API-Key": self.api_key or ""})
        except httpx.HTTPError as exc:
            self._failed(query, None, type(exc).__name__)
            return None
        try:
            data = response.json()
        except ValueError:
            data = None
        if response.status_code != 200 or not isinstance(data, dict) or data.get("status") != "success":
            error = data.get("error") if isinstance(data, dict) else None
            self._failed(query, response.status_code, f"HTTP {response.status_code}{f': {error}' if error else ''}")
            return None
        self._failures_in_a_row = 0
        results = (data.get("data") or {}).get("results") or []
        results = [r for r in results if isinstance(r, dict)]
        usage = data.get("usage") or (data.get("data") or {}).get("usage") or {}
        credits = usage.get("total_credits") if isinstance(usage, dict) else None
        self._add_spend(float(credits) if isinstance(credits, (int, float)) else estimated_credits(len(results)))
        self._store(query, max_results, results)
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


# "Unified" alone is a consolidated city-county ("Unified Government of Wyandotte County"), not a school district.
_SCHOOL_NAME = re.compile(r"\b(?:school|schools|isd|cisd|usd)\b", re.IGNORECASE)
_TOWNSHIP_NAME = re.compile(r"\btownship\b", re.IGNORECASE)
# Only after the first word: "District Heights" is a city.
_BOARD_NAME = re.compile(r"\b(?:district|authority|commission|board)\b", re.IGNORECASE)


def meeting_query(name: str, state_code: str, *, is_county: bool) -> str:
    """The search words for a place's meeting videos, by the kind of body that meets (#4922).

    - county: "Tuscaloosa County AL commission meeting"
    - school district: "Valdez City School District AK school board meeting"
    - township or special district: "Hanover Township PA board meeting"
    - any other place: "Tuscaloosa AL council meeting"

    "Council meeting" for a school district returned city councils and TV news, and no channel was kept.
    """
    plain = re.sub(r"\s+", " ", (name or "").strip())
    if is_county:
        plain = re.sub(r"\s+county$", "", plain, flags=re.IGNORECASE)
        return f"{plain} County {state_code} commission meeting"
    if _SCHOOL_NAME.search(plain):
        return f"{plain} {state_code} school board meeting"
    after_first_word = plain.split(" ", 1)[1] if " " in plain else ""
    if _TOWNSHIP_NAME.search(plain) or _BOARD_NAME.search(after_first_word):
        return f"{plain} {state_code} board meeting"
    return f"{plain} {state_code} council meeting"
