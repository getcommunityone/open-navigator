"""Continuous US YouTube meeting crawler (issue #4444).

Keeps every known US meeting channel current and works through history in the
remaining time before the next pass:

1. **New-video pass** over every channel through the YouTube Data API uploads
   playlist (first uploads page, stopping at what we already hold), updating
   ``last_new_check_at`` and ``newest_listed_at``.
2. **Captions** for those newly listed videos.
3. Until the next pass is due, **history**: captions for listed videos missing
   them **best first** (meeting titles first, then newest year first: 2026,
   2025, 2024 and on), and then listing older uploads with spare API quota
   (updating ``history_page_token``, ``oldest_listed_at``, and ``history_done``).

A meeting not held or not finished yet isn't asked for, and a video that answered
"no captions" waits before it is asked again (#5677).

Safety rules:
- One shared advisory file lock (default ``~/.cache/open-navigator/youtube.lock``,
  ``fcntl.flock``) so no two YouTube crawlers run concurrently.
- One request at a time through ``vpn_guard`` (no parallel workers).
- On a 403, 429, or IP/request block, back off once and pause until the next
  pass. Never retry harder.
- Sign-in cookies are passed only as AGENTS.md allows (never logged or printed).

This module keeps its top-level imports lightweight (standard library,
``loguru``, ``meeting_type``, and ``vpn_guard``) and accepts injectable adapters
so orchestration, sorting, stop rules, locking, and SQL state updates are all
unit-testable offline.

CLI::

    python -m scrapers.youtube.continuous [--once] [--pass-hours 6] [--states ..] [--dry-run] [--lock-path ...]
"""

from __future__ import annotations

import argparse
import fcntl
import itertools
import json
import os
import re
import sys
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from loguru import logger

from scrapers.youtube.meeting_type import OTHER, meeting_type_from_title
from scrapers.youtube.vpn_guard import VPN_EXIT_CODE, VpnRequiredError, note_youtube_refusal, require_vpn

CRAWL_STATE_TABLE = "bronze.bronze_youtube_channel_crawl"

DEFAULT_LOCK_PATH = Path.home() / ".cache" / "open-navigator" / "youtube.lock"
DEFAULT_PASS_HOURS = 6.0
DEFAULT_CAPTION_DELAY_SECONDS = 25.0
DEFAULT_BACKOFF_SECONDS = 300.0
DEFAULT_HISTORY_API_BUDGET = 5000
DEFAULT_CAPTION_RATE_PER_HOUR = 100.0
# The first check of a channel with no stored video keeps this many days of uploads, as Discover's ``--days 45`` does.
FIRST_CHECK_DAYS = 45
LOCK_EXIT_CODE = 75  # EX_TEMPFAIL
CENTRAL_TZ = ZoneInfo("America/Chicago")

FETCH_ATTEMPTS_TABLE = "bronze.bronze_transcript_fetch_attempts"
# A video that answered "no captions" is left alone for a while. A new upload is asked again sooner, because
# YouTube can take days to caption a long meeting.
RETRY_DAYS = 30
RECENT_UPLOAD_DAYS = 14
RECENT_RETRY_DAYS = 3
# A recently published row with no length may be a stream not aired yet or still live, so the Data API is asked first.
CHECK_PUBLISHED_DAYS = 60
CHECK_BATCH_SIZE = 50  # one videos call, one unit
# Its own cap: the daily jobs pass --history-api-budget 0, which is about listing older uploads.
MAX_CHECK_UNITS_PER_PASS = 200
_UNFINISHED_BROADCASTS = frozenset({"upcoming", "live"})
SAVE_DURATION_SQL = (
    "UPDATE bronze.bronze_event_youtube SET duration_minutes = %s "
    "WHERE video_id = %s AND COALESCE(duration_minutes, 0) = 0"
)
# last_error of a request that failed, as the older backfill job stored it: no answer about captions, so no wait.
FAILED_REQUEST_ERRORS = (
    "ChunkedEncodingError|ConnectionError|ProxyError|SSLError|ProtocolError|Timeout|timed out|"
    "Max retries exceeded|YouTubeRequestFailed|HTTPError|Client Error|Server Error"
)
# Parameters: RECENT_UPLOAD_DAYS, RECENT_RETRY_DAYS, RETRY_DAYS.
WAITING_RETRY_SQL = f"""
EXISTS (
    SELECT 1 FROM {FETCH_ATTEMPTS_TABLE} a
    WHERE a.video_id = y.video_id
      AND COALESCE(a.last_error, '') !~ '{FAILED_REQUEST_ERRORS}'
      AND a.last_attempt_at > CURRENT_TIMESTAMP - make_interval(days =>
          CASE WHEN GREATEST(y.published_at, y.event_date::timestamp) > CURRENT_TIMESTAMP - make_interval(days => %s)
               THEN %s ELSE %s END)
)
""".strip()

CREATE_CRAWL_STATE_SCHEMA_SQL = "CREATE SCHEMA IF NOT EXISTS bronze;"

CREATE_CRAWL_STATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {CRAWL_STATE_TABLE} (
    channel_id TEXT PRIMARY KEY,
    last_new_check_at TIMESTAMPTZ,
    newest_listed_at TIMESTAMPTZ,
    oldest_listed_at TIMESTAMPTZ,
    history_page_token TEXT,
    history_done BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
""".strip()

UPSERT_NEW_CHECK_SQL = f"""
INSERT INTO {CRAWL_STATE_TABLE} (
    channel_id,
    last_new_check_at,
    newest_listed_at,
    oldest_listed_at,
    updated_at
) VALUES (
    %(channel_id)s,
    %(last_new_check_at)s,
    %(newest_listed_at)s,
    %(oldest_listed_at)s,
    %(updated_at)s
)
ON CONFLICT (channel_id) DO UPDATE SET
    last_new_check_at = EXCLUDED.last_new_check_at,
    newest_listed_at = GREATEST({CRAWL_STATE_TABLE}.newest_listed_at, EXCLUDED.newest_listed_at),
    oldest_listed_at = LEAST({CRAWL_STATE_TABLE}.oldest_listed_at, EXCLUDED.oldest_listed_at),
    updated_at = EXCLUDED.updated_at;
""".strip()

UPSERT_HISTORY_PAGE_SQL = f"""
INSERT INTO {CRAWL_STATE_TABLE} (
    channel_id,
    oldest_listed_at,
    history_page_token,
    history_done,
    updated_at
) VALUES (
    %(channel_id)s,
    %(oldest_listed_at)s,
    CASE WHEN %(history_done)s THEN NULL ELSE %(history_page_token)s END,
    %(history_done)s,
    %(updated_at)s
)
ON CONFLICT (channel_id) DO UPDATE SET
    oldest_listed_at = LEAST({CRAWL_STATE_TABLE}.oldest_listed_at, EXCLUDED.oldest_listed_at),
    history_page_token = CASE WHEN EXCLUDED.history_done THEN NULL ELSE EXCLUDED.history_page_token END,
    history_done = EXCLUDED.history_done,
    updated_at = EXCLUDED.updated_at;
""".strip()

SELECT_CRAWL_STATES_SQL = f"""
SELECT
    channel_id,
    last_new_check_at,
    newest_listed_at,
    oldest_listed_at,
    history_page_token,
    COALESCE(history_done, FALSE) AS history_done,
    updated_at
FROM {CRAWL_STATE_TABLE}
""".strip()

_BLOCK_STATUS_CODES = frozenset({403, 429})
_BLOCK_CLASS_NAMES = frozenset({"IPBLOCKED", "REQUESTBLOCKED", "TOOMANYREQUESTS"})
_BLOCK_CODE_RE = re.compile(r"\b(?:403|429)\b")
# The only caption API answers that mean there is nothing to fetch. After anything else the video is asked again.
_NO_CAPTION_CLASS_NAMES = frozenset({"TranscriptsDisabled", "NoTranscriptFound", "VideoUnavailable"})
# A stream or premiere that hasn't started has no captions yet, which is not the same as having none.
_NOT_STARTED_PHRASES = ("live event will begin", "premieres in", "premiere will begin")
# VideoUnplayable reasons that mean the video is gone for good. Any other reason is asked again.
_PRIVATE_REASON = "This video is private"
_CLOSED_ACCOUNT_REASON = "This video is no longer available because the YouTube account associated with this video has been"
_BLOCK_PHRASES = (
    "too many requests",
    "ipblocked",
    "ip block",
    "request blocked",
    "requestblocked",
    "rate_limited",
    "rate limit",
    "resource_exhausted",
    "quotaexceeded",
    "dailylimitexceeded",
    "forbidden",
)


class LockHeldError(RuntimeError):
    """Raised when the shared YouTube lock is already held by another process."""


class BlockError(RuntimeError):
    """Raised on HTTP 403/429, quota exhaustion without a spare key, or IP/request blocks."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class UpcomingStreamError(RuntimeError):
    """Raised when the caption API says the stream or premiere hasn't started."""


@dataclass(frozen=True)
class ChannelRef:
    """One US YouTube meeting channel to crawl."""

    channel_id: str
    jurisdiction_id: str = ""
    jurisdiction_name: str = ""
    jurisdiction_type: str = "municipality"
    state_code: str = ""
    channel_title: str = ""
    channel_type: str = "municipal"


@dataclass
class ChannelCrawlState:
    """Row from ``bronze.bronze_youtube_channel_crawl``."""

    channel_id: str
    last_new_check_at: datetime | None = None
    newest_listed_at: datetime | None = None
    oldest_listed_at: datetime | None = None
    history_page_token: str | None = None
    history_done: bool = False
    updated_at: datetime | None = None


@dataclass(frozen=True)
class VideoCandidate:
    """A listed YouTube video eligible for caption fetching."""

    video_id: str
    channel_id: str
    title: str = ""
    published_at: datetime | str | None = None
    event_date: datetime | str | None = None
    jurisdiction_id: str = ""
    jurisdiction_name: str = ""
    jurisdiction_type: str = "municipality"
    state_code: str = ""
    audio_file_path: str | None = None
    upcoming: bool = False  # the Data API says it is still to come, or live now
    duration_minutes: int | None = None


@dataclass
class NewCheckResult:
    """Outcome of checking a channel's uploads playlist for new videos."""

    new_videos: list[VideoCandidate] = field(default_factory=list)
    newest_listed_at: datetime | None = None
    oldest_listed_at: datetime | None = None
    api_units_used: int = 1
    initial_history_page_token: str | None = None
    history_exhausted: bool = False


@dataclass
class HistoryPageResult:
    """Outcome of listing one older uploads playlist page."""

    videos_listed: int = 0
    oldest_listed_at: datetime | None = None
    next_page_token: str | None = None
    history_done: bool = False
    api_units_used: int = 1


@dataclass
class PassStats:
    """Structured totals logged at the end of every pass."""

    started_at: datetime
    finished_at: datetime | None = None
    pass_hours: float = DEFAULT_PASS_HOURS
    dry_run: bool = False
    channels_checked: int = 0
    new_videos: int = 0
    new_captions_fetched: int = 0
    history_captions_fetched: int = 0
    captions_fetched: int = 0
    captions_failed: int = 0
    captions_upcoming: int = 0  # not held yet, so not failed
    captions_waiting_retry: int = 0  # waiting after a recent "no captions", counted when the pass ends
    history_pages_listed: int = 0
    history_videos_listed: int = 0
    history_channels_done: int = 0
    api_units_used: int = 0
    blocks: int = 0
    paused_for_block: bool = False
    paused_reason: str | None = None
    paused_until: datetime | None = None
    history_left: int = 0
    history_channels_left: int = 0
    projected_days_left: float | None = None

    def to_log_dict(self) -> dict[str, Any]:
        """JSON-serializable pass summary for logs and status reporting."""
        return {
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "pass_hours": self.pass_hours,
            "dry_run": self.dry_run,
            "channels_checked": self.channels_checked,
            "new_videos": self.new_videos,
            "new_captions_fetched": self.new_captions_fetched,
            "history_captions_fetched": self.history_captions_fetched,
            "captions_fetched": self.captions_fetched,
            "captions_failed": self.captions_failed,
            "captions_upcoming": self.captions_upcoming,
            "captions_waiting_retry": self.captions_waiting_retry,
            "history_pages_listed": self.history_pages_listed,
            "history_videos_listed": self.history_videos_listed,
            "history_channels_done": self.history_channels_done,
            "api_units_used": self.api_units_used,
            "blocks": self.blocks,
            "paused_for_block": self.paused_for_block,
            "paused_reason": self.paused_reason,
            "paused_until": _iso(self.paused_until),
            "history_left": self.history_left,
            "history_channels_left": self.history_channels_left,
            "projected_days_left": self.projected_days_left,
        }


class CrawlerAdapter(Protocol):
    """Data and YouTube I/O hooks injected into :func:`run_pass`."""

    def list_channels(self, states: Sequence[str] | None) -> list[ChannelRef]: ...

    def load_states(self, channel_ids: Sequence[str]) -> dict[str, ChannelCrawlState]: ...

    def check_channel_new_videos(
        self,
        channel: ChannelRef,
        state: ChannelCrawlState | None,
    ) -> NewCheckResult: ...

    def record_new_check(
        self,
        channel_id: str,
        *,
        checked_at: datetime,
        newest_listed_at: datetime | None,
        oldest_listed_at: datetime | None,
    ) -> None: ...

    def fetch_caption(self, video: VideoCandidate) -> bool: ...

    def list_missing_captions(
        self,
        states: Sequence[str] | None,
        *,
        exclude_video_ids: set[str] | None = None,
    ) -> list[VideoCandidate]: ...

    def list_history_page(
        self,
        channel: ChannelRef,
        state: ChannelCrawlState | None,
    ) -> HistoryPageResult: ...

    def record_history_page(
        self,
        channel_id: str,
        *,
        oldest_listed_at: datetime | None,
        next_page_token: str | None,
        history_done: bool,
        updated_at: datetime,
    ) -> None: ...

    def check_videos(self, videos: Sequence[VideoCandidate]) -> list[VideoCandidate]: ...

    def count_waiting_retry(self, states: Sequence[str] | None) -> int: ...

    def count_history_left(self, states: Sequence[str] | None) -> int: ...

    def count_history_channels_left(self, states: Sequence[str] | None) -> int: ...


def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC).isoformat()
    return dt.isoformat()


def _parse_dt(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    text = str(value).strip()
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    return None


def _video_year(video: VideoCandidate) -> int:
    dt = _parse_dt(video.event_date) or _parse_dt(video.published_at)
    return dt.year if dt is not None else 0


def _video_timestamp(video: VideoCandidate) -> float:
    dt = _parse_dt(video.event_date) or _parse_dt(video.published_at)
    return dt.timestamp() if dt is not None else 0.0


def is_meeting_title(title: str | None) -> bool:
    """True when ``title`` names a government meeting body or session."""
    return meeting_type_from_title(title) != OTHER


def history_sort_key(video: VideoCandidate) -> tuple[int, int, float, str]:
    """Best-first history key: meeting titles first, then newest year first (2026, 2025, 2024...)."""
    meeting_rank = 0 if is_meeting_title(video.title) else 1
    return (meeting_rank, -_video_year(video), -_video_timestamp(video), video.video_id)


def is_upcoming(video: VideoCandidate, now: datetime) -> bool:
    """True when the meeting may not have finished yet, so there are no captions to ask for."""
    if video.upcoming:
        return True
    if (video.duration_minutes or 0) > 0:
        return False  # it is recorded, whatever date its title gave it (a typo can put it a year ahead)
    when = video.event_date or video.published_at
    parsed = _parse_dt(when)
    if parsed is None:
        return False
    if len(str(when).strip()) != 10:
        return parsed > now
    published = _parse_dt(video.published_at)
    if published is not None and published.astimezone(UTC).date() == parsed.date():
        return published > now  # the date is only the upload's UTC date, a day ahead for a US evening
    return parsed.date() >= now.astimezone(CENTRAL_TZ).date()  # a bare date: today waits for tomorrow


def _needs_check(video: VideoCandidate, now: datetime) -> bool:
    published = _parse_dt(video.published_at)
    return (
        not video.upcoming
        and not video.duration_minutes
        and published is not None
        and published > now - timedelta(days=CHECK_PUBLISHED_DAYS)
    )


def _check_before_asking(
    videos: Sequence[VideoCandidate],
    adapter: CrawlerAdapter,
    stats: PassStats,
    *,
    now: datetime,
    vpn_guard: Callable[[], None],
) -> Iterator[VideoCandidate]:
    """The videos to ask captions for, checking doubtful ones only as the pass reaches them.

    One Data API call covers the next 50 doubtful rows. Unfinished ones are left out and counted. When the API can't
    answer, they are asked anyway and, having no length, never recorded as having no captions.
    """
    checked: dict[str, VideoCandidate] = {}
    calls = 0
    checking = True
    for index, video in enumerate(videos):
        if (
            checking
            and calls < MAX_CHECK_UNITS_PER_PASS
            and video.video_id not in checked
            and _needs_check(video, now)
        ):
            doubtful = (v for v in itertools.islice(videos, index, None) if _needs_check(v, now))
            batch = list(itertools.islice(doubtful, CHECK_BATCH_SIZE))
            checked.update({v.video_id: v for v in batch})  # asked about once, answered or not
            calls += 1
            try:
                vpn_guard()
                checked.update({v.video_id: v for v in adapter.check_videos(batch)})
                stats.api_units_used += 1
            except VpnRequiredError:
                raise
            except Exception as exc:  # noqa: BLE001 - the check saves requests; the pass goes on without it
                checking = not is_block_error(exc)  # no quota or refused: don't ask the Data API again this pass
                logger.warning("Could not check {} recording(s) with the Data API: {}", len(batch), exc)
        video = checked.get(video.video_id, video)
        if video.upcoming:
            stats.captions_upcoming += 1
        else:
            yield video


def sort_history_videos(videos: Sequence[VideoCandidate]) -> list[VideoCandidate]:
    """Return videos sorted best-first for history caption fetching."""
    return sorted(videos, key=history_sort_key)


def is_block_error(exc: BaseException) -> bool:
    """True for HTTP 403/429, quota exhaustion, or YouTube IP/request blocks."""
    if isinstance(exc, BlockError):
        return True
    status = getattr(exc, "status_code", None)
    if status is None:
        resp = getattr(exc, "resp", None)
        status = getattr(resp, "status", None) if resp is not None else None
    if status is None:
        status = getattr(exc, "code", None)
    try:
        if status is not None and int(status) in _BLOCK_STATUS_CODES:
            return True
    except (TypeError, ValueError):
        pass
    name = type(exc).__name__.upper()
    if name in _BLOCK_CLASS_NAMES:
        return True
    msg = str(exc).lower()
    if _BLOCK_CODE_RE.search(msg):
        return True
    return any(phrase in msg for phrase in _BLOCK_PHRASES)


def project_days_left(
    history_left: int,
    *,
    captions_fetched: int,
    elapsed_seconds: float,
    fallback_rate_per_hour: float = DEFAULT_CAPTION_RATE_PER_HOUR,
) -> float | None:
    """Project days left to finish ``history_left`` captions at the measured (or fallback) rate."""
    if history_left <= 0:
        return 0.0
    if captions_fetched > 0 and elapsed_seconds > 0:
        rate_per_hour = (captions_fetched / elapsed_seconds) * 3600.0
    elif fallback_rate_per_hour > 0:
        rate_per_hour = float(fallback_rate_per_hour)
    else:
        return None
    return round(history_left / (rate_per_hour * 24.0), 1)


def _read_lock_holder(fd: int) -> dict[str, Any]:
    try:
        raw = os.pread(fd, 8192, 0).decode(errors="replace")
        data = json.loads(raw) if raw.strip() else {}
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _describe_lock_holder(holder: dict[str, Any]) -> str:
    if not holder:
        return "another YouTube crawler"
    pid = holder.get("pid", "?")
    since = holder.get("since", "unknown time")
    argv = holder.get("argv", "")
    return f"pid {pid} since {since}" + (f" ({argv})" if argv else "")


@contextmanager
def youtube_lock(
    path: Path | str = DEFAULT_LOCK_PATH,
    *,
    wait_seconds: float = 0.0,
    poll_seconds: float = 5.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> Iterator[Path]:
    """Acquire the shared advisory lock (``fcntl.flock``) across all YouTube crawlers.

    Never unlinks the lock file on exit, because unlinking breaks ``flock``
    mutual exclusion for waiting processes.
    """
    lock_path = Path(path).expanduser()
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    deadline = clock() + max(0.0, wait_seconds)
    acquired = False
    try:
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except BlockingIOError as exc:
                now = clock()
                if now >= deadline:
                    desc = _describe_lock_holder(_read_lock_holder(fd))
                    raise LockHeldError(
                        f"YouTube lock {lock_path} is already held by {desc}"
                    ) from exc
                sleep(min(max(0.1, poll_seconds), max(0.0, deadline - now)))

        holder = {
            "pid": os.getpid(),
            "since": datetime.now(UTC).isoformat(timespec="seconds"),
            "cwd": os.getcwd(),
            "argv": " ".join(sys.argv)[:500],
        }
        os.ftruncate(fd, 0)
        os.pwrite(fd, json.dumps(holder).encode(), 0)
        yield lock_path
    finally:
        if acquired:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
        try:
            os.close(fd)
        except OSError:
            pass


def ensure_crawl_state_table(conn: Any) -> None:
    """Create ``bronze.bronze_youtube_channel_crawl`` if missing (lock-safe per #534)."""
    from scrapers.youtube.schema_guard import is_base_table, set_local_lock_timeout

    if is_base_table(conn, CRAWL_STATE_TABLE):
        conn.commit()
        return
    cur = conn.cursor()
    try:
        set_local_lock_timeout(cur)
        cur.execute(CREATE_CRAWL_STATE_SCHEMA_SQL)
        cur.execute(CREATE_CRAWL_STATE_TABLE_SQL)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def load_crawl_states(
    conn: Any,
    channel_ids: Sequence[str] | None = None,
) -> dict[str, ChannelCrawlState]:
    """Load per-channel crawl state rows keyed by ``channel_id``."""
    ids = [c.strip() for c in (channel_ids or []) if c and c.strip()]
    if channel_ids is not None and not ids:
        return {}
    sql = SELECT_CRAWL_STATES_SQL
    params: tuple[Any, ...] = ()
    if ids:
        sql += " WHERE channel_id = ANY(%s)"
        params = (ids,)
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        rows = cur.fetchall()
    finally:
        cur.close()
    out: dict[str, ChannelCrawlState] = {}
    for row in rows:
        if isinstance(row, dict):
            state = ChannelCrawlState(
                channel_id=row["channel_id"],
                last_new_check_at=row.get("last_new_check_at"),
                newest_listed_at=row.get("newest_listed_at"),
                oldest_listed_at=row.get("oldest_listed_at"),
                history_page_token=row.get("history_page_token"),
                history_done=bool(row.get("history_done")),
                updated_at=row.get("updated_at"),
            )
        else:
            state = ChannelCrawlState(
                channel_id=row[0],
                last_new_check_at=row[1],
                newest_listed_at=row[2],
                oldest_listed_at=row[3],
                history_page_token=row[4],
                history_done=bool(row[5]),
                updated_at=row[6],
            )
        out[state.channel_id] = state
    return out


def record_new_check(
    conn: Any,
    channel_id: str,
    *,
    checked_at: datetime,
    newest_listed_at: datetime | None = None,
    oldest_listed_at: datetime | None = None,
) -> None:
    """Persist a channel's new-video check timestamp and newest/oldest seen upload."""
    cur = conn.cursor()
    try:
        cur.execute(
            UPSERT_NEW_CHECK_SQL,
            {
                "channel_id": channel_id,
                "last_new_check_at": checked_at,
                "newest_listed_at": newest_listed_at,
                "oldest_listed_at": oldest_listed_at,
                "updated_at": checked_at,
            },
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def record_history_page(
    conn: Any,
    channel_id: str,
    *,
    oldest_listed_at: datetime | None,
    next_page_token: str | None,
    history_done: bool,
    updated_at: datetime,
) -> None:
    """Persist progress after fetching one older uploads playlist page."""
    cur = conn.cursor()
    try:
        cur.execute(
            UPSERT_HISTORY_PAGE_SQL,
            {
                "channel_id": channel_id,
                "oldest_listed_at": oldest_listed_at,
                "history_page_token": next_page_token,
                "history_done": bool(history_done),
                "updated_at": updated_at,
            },
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def _pause_for_block(
    stats: PassStats,
    exc: BaseException,
    *,
    next_pass_at: datetime,
    backoff_seconds: float,
    sleep: Callable[[float], None],
    context: str,
) -> None:
    stats.blocks += 1
    stats.paused_for_block = True
    stats.paused_reason = f"{context}: {type(exc).__name__}: {str(exc)[:300]}"
    stats.paused_until = next_pass_at
    logger.warning(
        "YouTube block/rate-limit during {} ({}); backing off {:.0f}s and pausing until {}",
        context,
        type(exc).__name__,
        backoff_seconds,
        _iso(next_pass_at),
    )
    if backoff_seconds > 0:
        sleep(backoff_seconds)


def _sleep_respecting_deadline(
    seconds: float,
    *,
    now_fn: Callable[[], datetime],
    deadline: datetime,
    sleep: Callable[[float], None],
    stop_event: threading.Event | None,
) -> None:
    if seconds <= 0:
        return
    remaining = (deadline - now_fn()).total_seconds()
    wait = min(seconds, max(0.0, remaining))
    if wait <= 0:
        return
    if stop_event is not None and sleep is time.sleep:
        stop_event.wait(wait)
    else:
        sleep(wait)


def _finalize_stats(
    stats: PassStats,
    adapter: CrawlerAdapter,
    *,
    states: Sequence[str] | None,
    now_fn: Callable[[], datetime],
    fallback_rate_per_hour: float,
) -> PassStats:
    stats.finished_at = now_fn()
    elapsed = max(0.0, (stats.finished_at - stats.started_at).total_seconds())
    try:
        stats.history_left = int(adapter.count_history_left(states))
    except Exception as exc:  # noqa: BLE001 - keep logging pass totals even if count fails
        logger.warning("Could not count remaining history captions: {}", exc)
    try:
        stats.history_channels_left = int(adapter.count_history_channels_left(states))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not count remaining history channels: {}", exc)
    try:
        stats.captions_waiting_retry = int(adapter.count_waiting_retry(states))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not count captions waiting for a retry: {}", exc)
    stats.projected_days_left = project_days_left(
        stats.history_left,
        captions_fetched=stats.captions_fetched,
        elapsed_seconds=elapsed,
        fallback_rate_per_hour=fallback_rate_per_hour,
    )
    logger.info(
        "YouTube pass done (dry_run={}): channels_checked={}, new_videos={}, captions_fetched={} "
        "(new={}, history={}), captions_upcoming={}, captions_waiting_retry={}, blocks={}, "
        "history_left={}, history_channels_left={}, "
        "projected_days_left={}, api_units_used={}",
        stats.dry_run,
        stats.channels_checked,
        stats.new_videos,
        stats.captions_fetched,
        stats.new_captions_fetched,
        stats.history_captions_fetched,
        stats.captions_upcoming,
        stats.captions_waiting_retry,
        stats.blocks,
        stats.history_left,
        stats.history_channels_left,
        stats.projected_days_left,
        stats.api_units_used,
    )
    logger.info("pass_summary={}", json.dumps(stats.to_log_dict(), sort_keys=True))
    return stats


def run_pass(
    adapter: CrawlerAdapter,
    *,
    states: Sequence[str] | None = None,
    pass_hours: float = DEFAULT_PASS_HOURS,
    dry_run: bool = False,
    caption_delay_seconds: float = DEFAULT_CAPTION_DELAY_SECONDS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    history_api_budget: int = DEFAULT_HISTORY_API_BUDGET,
    max_history_captions: int | None = None,
    fallback_rate_per_hour: float = DEFAULT_CAPTION_RATE_PER_HOUR,
    vpn_guard: Callable[[], None] = require_vpn,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    sleep: Callable[[float], None] = time.sleep,
    stop_event: threading.Event | None = None,
) -> PassStats:
    """Execute one continuous crawler pass in strict order.

    1. New-video check over every channel (Data API uploads playlist).
    2. Captions for those newly listed videos.
    3. Until ``started_at + pass_hours``: history captions best-first, then
       older uploads pages with spare API quota.
    """
    started_at = clock()
    next_pass_at = started_at + timedelta(hours=pass_hours)
    stats = PassStats(started_at=started_at, pass_hours=pass_hours, dry_run=dry_run)

    channels = adapter.list_channels(states)
    channel_states = adapter.load_states([c.channel_id for c in channels])

    if dry_run:
        missing = adapter.list_missing_captions(states)
        now = clock()
        stats.captions_upcoming = sum(is_upcoming(v, now) for v in missing)
        pending_history_channels = [
            c for c in channels if not (channel_states.get(c.channel_id) and channel_states[c.channel_id].history_done)
        ]
        logger.info(
            "DRY RUN: would check {} channel(s) for new videos, {} listed video(s) missing captions "
            "(best-first), and {} channel(s) with incomplete history. No YouTube calls or DB writes.",
            len(channels),
            len(missing) - stats.captions_upcoming,
            len(pending_history_channels),
        )
        return _finalize_stats(
            stats,
            adapter,
            states=states,
            now_fn=clock,
            fallback_rate_per_hour=fallback_rate_per_hour,
        )

    # 1. New-video pass over every channel (uploads playlist, stopping at what we hold).
    newly_listed: list[VideoCandidate] = []
    seen_new_ids: set[str] = set()
    for channel in channels:
        if stop_event is not None and stop_event.is_set():
            break
        state = channel_states.get(channel.channel_id)
        try:
            vpn_guard()
            result = adapter.check_channel_new_videos(channel, state)
        except VpnRequiredError:
            raise
        except Exception as exc:
            if is_block_error(exc):
                _pause_for_block(
                    stats,
                    exc,
                    next_pass_at=next_pass_at,
                    backoff_seconds=backoff_seconds,
                    sleep=sleep,
                    context=f"new-video check {channel.channel_id}",
                )
                return _finalize_stats(
                    stats,
                    adapter,
                    states=states,
                    now_fn=clock,
                    fallback_rate_per_hour=fallback_rate_per_hour,
                )
            logger.warning("New-video check failed for {}: {}", channel.channel_id, exc)
            continue

        checked_at = clock()
        adapter.record_new_check(
            channel.channel_id,
            checked_at=checked_at,
            newest_listed_at=result.newest_listed_at,
            oldest_listed_at=result.oldest_listed_at,
        )
        if state is None:
            state = ChannelCrawlState(
                channel_id=channel.channel_id,
                last_new_check_at=checked_at,
                newest_listed_at=result.newest_listed_at,
                oldest_listed_at=result.oldest_listed_at,
            )
            channel_states[channel.channel_id] = state
        else:
            state.last_new_check_at = checked_at
            if result.newest_listed_at and (
                state.newest_listed_at is None or result.newest_listed_at > state.newest_listed_at
            ):
                state.newest_listed_at = result.newest_listed_at
            if result.oldest_listed_at and (
                state.oldest_listed_at is None or result.oldest_listed_at < state.oldest_listed_at
            ):
                state.oldest_listed_at = result.oldest_listed_at

        # Seed history pagination only when we have not started walking older pages yet.
        if (
            not state.history_done
            and state.history_page_token is None
            and (result.initial_history_page_token is not None or result.history_exhausted)
        ):
            adapter.record_history_page(
                channel.channel_id,
                oldest_listed_at=state.oldest_listed_at,
                next_page_token=result.initial_history_page_token,
                history_done=result.history_exhausted,
                updated_at=checked_at,
            )
            state.history_page_token = None if result.history_exhausted else result.initial_history_page_token
            state.history_done = result.history_exhausted

        stats.channels_checked += 1
        stats.api_units_used += max(0, int(result.api_units_used))
        for video in result.new_videos:
            if video.video_id not in seen_new_ids:
                seen_new_ids.add(video.video_id)
                newly_listed.append(video)
        stats.new_videos = len(newly_listed)

    # 2. Captions for those newly listed videos, meetings first. A catch-up can list thousands, so this stops when the
    # next pass is due; what is left is an ordinary listed video with no captions, which the history step takes.
    now = clock()
    ready = [v for v in newly_listed if not is_upcoming(v, now)]
    stats.captions_upcoming = len(newly_listed) - len(ready)
    newly_listed = sort_history_videos(ready)
    for idx, video in enumerate(newly_listed):
        if clock() >= next_pass_at or (stop_event is not None and stop_event.is_set()):
            break
        try:
            vpn_guard()
            fetched = bool(adapter.fetch_caption(video))
        except VpnRequiredError:
            raise
        except UpcomingStreamError:
            fetched = None  # still a request, so the delay below applies
        except Exception as exc:
            if is_block_error(exc):
                _pause_for_block(
                    stats,
                    exc,
                    next_pass_at=next_pass_at,
                    backoff_seconds=backoff_seconds,
                    sleep=sleep,
                    context=f"new caption {video.video_id}",
                )
                return _finalize_stats(
                    stats,
                    adapter,
                    states=states,
                    now_fn=clock,
                    fallback_rate_per_hour=fallback_rate_per_hour,
                )
            stats.captions_failed += 1
            logger.info("New caption fetch failed for {}: {}", video.video_id, exc)
            continue

        if fetched is None:
            stats.captions_upcoming += 1
        elif fetched:
            stats.new_captions_fetched += 1
            stats.captions_fetched += 1
        else:
            stats.captions_failed += 1

        if idx + 1 < len(newly_listed):
            _sleep_respecting_deadline(
                caption_delay_seconds,
                now_fn=clock,
                deadline=next_pass_at,
                sleep=sleep,
                stop_event=stop_event,
            )

    # 3a. History captions until the next pass is due, best first.
    units_before_checks = stats.api_units_used
    if clock() < next_pass_at and not (stop_event is not None and stop_event.is_set()):
        missing = adapter.list_missing_captions(states, exclude_video_ids=seen_new_ids)
        now = clock()
        ready = [v for v in missing if not is_upcoming(v, now)]
        stats.captions_upcoming += len(missing) - len(ready)
        ordered = sort_history_videos(ready)
        queue = _check_before_asking(ordered, adapter, stats, now=now, vpn_guard=vpn_guard)
        if max_history_captions is not None:
            queue = itertools.islice(queue, max(0, max_history_captions))
        for video in queue:
            if clock() >= next_pass_at or (stop_event is not None and stop_event.is_set()):
                break
            try:
                vpn_guard()
                fetched = bool(adapter.fetch_caption(video))
            except VpnRequiredError:
                raise
            except UpcomingStreamError:
                fetched = None
            except Exception as exc:
                if is_block_error(exc):
                    _pause_for_block(
                        stats,
                        exc,
                        next_pass_at=next_pass_at,
                        backoff_seconds=backoff_seconds,
                        sleep=sleep,
                        context=f"history caption {video.video_id}",
                    )
                    return _finalize_stats(
                        stats,
                        adapter,
                        states=states,
                        now_fn=clock,
                        fallback_rate_per_hour=fallback_rate_per_hour,
                    )
                stats.captions_failed += 1
                logger.info("History caption fetch failed for {}: {}", video.video_id, exc)
                continue

            if fetched is None:
                stats.captions_upcoming += 1
            elif fetched:
                stats.history_captions_fetched += 1
                stats.captions_fetched += 1
            else:
                stats.captions_failed += 1

            if video.video_id != ordered[-1].video_id:
                _sleep_respecting_deadline(
                    caption_delay_seconds,
                    now_fn=clock,
                    deadline=next_pass_at,
                    sleep=sleep,
                    stop_event=stop_event,
                )

    # 3b. List older uploads with spare API quota while time remains before the next pass.
    spare_budget = max(0, int(history_api_budget) - (stats.api_units_used - units_before_checks))
    if spare_budget > 0 and clock() < next_pass_at and not (stop_event is not None and stop_event.is_set()):
        pending_channels = [
            c
            for c in channels
            if not (channel_states.get(c.channel_id) and channel_states[c.channel_id].history_done)
        ]
        for channel in pending_channels:
            if spare_budget <= 0 or clock() >= next_pass_at:
                break
            if stop_event is not None and stop_event.is_set():
                break
            state = channel_states.get(channel.channel_id)
            try:
                vpn_guard()
                page = adapter.list_history_page(channel, state)
            except VpnRequiredError:
                raise
            except Exception as exc:
                if is_block_error(exc):
                    _pause_for_block(
                        stats,
                        exc,
                        next_pass_at=next_pass_at,
                        backoff_seconds=backoff_seconds,
                        sleep=sleep,
                        context=f"history page {channel.channel_id}",
                    )
                    return _finalize_stats(
                        stats,
                        adapter,
                        states=states,
                        now_fn=clock,
                        fallback_rate_per_hour=fallback_rate_per_hour,
                    )
                logger.warning("History listing failed for {}: {}", channel.channel_id, exc)
                continue

            updated_at = clock()
            adapter.record_history_page(
                channel.channel_id,
                oldest_listed_at=page.oldest_listed_at,
                next_page_token=page.next_page_token,
                history_done=page.history_done,
                updated_at=updated_at,
            )
            if state is None:
                state = ChannelCrawlState(channel_id=channel.channel_id)
                channel_states[channel.channel_id] = state
            if page.oldest_listed_at and (
                state.oldest_listed_at is None or page.oldest_listed_at < state.oldest_listed_at
            ):
                state.oldest_listed_at = page.oldest_listed_at
            state.history_page_token = None if page.history_done else page.next_page_token
            state.history_done = page.history_done
            state.updated_at = updated_at

            used = max(0, int(page.api_units_used))
            spare_budget -= used
            stats.api_units_used += used
            stats.history_pages_listed += 1
            stats.history_videos_listed += max(0, int(page.videos_listed))
            if page.history_done:
                stats.history_channels_done += 1

    return _finalize_stats(
        stats,
        adapter,
        states=states,
        now_fn=clock,
        fallback_rate_per_hour=fallback_rate_per_hour,
    )


def run_loop(
    adapter: CrawlerAdapter,
    *,
    once: bool = False,
    states: Sequence[str] | None = None,
    pass_hours: float = DEFAULT_PASS_HOURS,
    dry_run: bool = False,
    caption_delay_seconds: float = DEFAULT_CAPTION_DELAY_SECONDS,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    history_api_budget: int = DEFAULT_HISTORY_API_BUDGET,
    max_history_captions: int | None = None,
    fallback_rate_per_hour: float = DEFAULT_CAPTION_RATE_PER_HOUR,
    vpn_guard: Callable[[], None] = require_vpn,
    wait_for_vpn: Callable[[], None] | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    sleep: Callable[[float], None] = time.sleep,
    stop_event: threading.Event | None = None,
) -> list[PassStats]:
    """Run one pass (``once=True``) or repeat every ``pass_hours`` until stopped."""
    results: list[PassStats] = []
    while True:
        try:
            stats = run_pass(
                adapter,
                states=states,
                pass_hours=pass_hours,
                dry_run=dry_run,
                caption_delay_seconds=caption_delay_seconds,
                backoff_seconds=backoff_seconds,
                history_api_budget=history_api_budget,
                max_history_captions=max_history_captions,
                fallback_rate_per_hour=fallback_rate_per_hour,
                vpn_guard=vpn_guard,
                clock=clock,
                sleep=sleep,
                stop_event=stop_event,
            )
            results.append(stats)
        except VpnRequiredError:
            if once or wait_for_vpn is None:
                raise
            wait_for_vpn()
            continue

        if once or (stop_event is not None and stop_event.is_set()):
            return results

        next_pass_at = stats.started_at + timedelta(hours=pass_hours)
        remaining = (next_pass_at - clock()).total_seconds()
        if remaining > 0:
            logger.info("Sleeping {:.0f}s until next YouTube pass at {}", remaining, _iso(next_pass_at))
            if stop_event is not None and sleep is time.sleep:
                stop_event.wait(remaining)
            else:
                sleep(remaining)
        if stop_event is not None and stop_event.is_set():
            return results


class PostgresYouTubeAdapter:
    """Live adapter backed by Postgres, the YouTube Data API key pool, and existing helpers.

    All heavy dependencies (``psycopg2``, ``urllib``, caption/loader modules)
    are imported lazily inside methods so this module stays importable offline.
    """

    def __init__(
        self,
        database_url: str,
        *,
        cookies_file: str | None = None,
        policy_cache_dir: Path | None = None,
        connect: Callable[[str], Any] | None = None,
    ) -> None:
        self.database_url = database_url
        self.cookies_file = cookies_file
        self.policy_cache_dir = policy_cache_dir
        if connect is None:
            import psycopg2

            connect = psycopg2.connect
        self._connect = connect
        self.conn = self._connect(database_url)
        ensure_crawl_state_table(self.conn)
        self._ensure_fetch_attempts_table()
        self._loader: Any | None = None
        self._key_pool: Any | None = None

    @staticmethod
    def _is_connection_error(exc: BaseException) -> bool:
        """True for a dropped or closed psycopg2 connection (never API/block/programming errors)."""
        if isinstance(exc, (BlockError, VpnRequiredError, UpcomingStreamError)):
            return False
        try:
            import psycopg2

            if isinstance(exc, (psycopg2.InterfaceError, psycopg2.OperationalError)):
                return True
        except Exception:  # noqa: BLE001 - offline test environment without psycopg2
            pass
        return type(exc).__name__ in {"InterfaceError", "OperationalError"}

    def _reconnect(self) -> None:
        old = getattr(self, "conn", None)
        if old is not None:
            try:
                old.close()
            except Exception:  # noqa: BLE001
                pass
        connect = getattr(self, "_connect", None)
        if connect is None:
            import psycopg2

            connect = psycopg2.connect
            self._connect = connect
        self.conn = connect(self.database_url)
        logger.warning("Reconnected to Postgres after dropped connection")

    def _with_reconnect(self, fn: Callable[[], Any]) -> Any:
        """Run a DB operation, reconnecting and retrying once if Postgres dropped the connection (#5895)."""
        if getattr(self.conn, "closed", 0) != 0:
            self._reconnect()
        try:
            return fn()
        except Exception as exc:
            if not self._is_connection_error(exc):
                raise
            self._reconnect()
            return fn()

    def _ensure_fetch_attempts_table(self) -> None:
        from scrapers.youtube.schema_guard import is_base_table

        if not is_base_table(self.conn, FETCH_ATTEMPTS_TABLE):
            # Imported here: the module loads .env when imported.
            from scrapers.youtube.backfill_transcripts import (
                ensure_transcript_fetch_attempts_table,
            )

            ensure_transcript_fetch_attempts_table(self.conn)
        self.conn.commit()

    def close(self) -> None:
        if self._loader is not None:
            try:
                self._loader.close()
            except Exception:  # noqa: BLE001
                pass
            self._loader = None
        try:
            self.conn.close()
        except Exception:  # noqa: BLE001
            pass

    def _get_key_pool(self) -> Any:
        if self._key_pool is None:
            from scrapers.youtube.youtube_api_keys import default_pool

            self._key_pool = default_pool()
        return self._key_pool

    def _api_get(self, path: str, params: dict[str, str]) -> tuple[dict[str, Any], int]:
        import urllib.error
        import urllib.parse
        import urllib.request

        from scrapers.youtube.youtube_api_keys import is_quota_error

        pool = self._get_key_pool()
        while True:
            key = pool.current()
            if not key:
                pool.note_skipped(f"youtube/v3/{path}")
                raise BlockError("All YouTube Data API keys are out of quota", status_code=403)
            query = urllib.parse.urlencode({**params, "key": key})
            url = f"https://www.googleapis.com/youtube/v3/{path}?{query}"
            try:
                with urllib.request.urlopen(url, timeout=30) as resp:
                    return json.load(resp), 1
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode(errors="replace")
                except OSError:
                    pass
                if exc.code == 403 and is_quota_error(body):
                    next_key = pool.mark_exhausted(key, f"quotaExceeded on {path}")
                    if next_key:
                        continue
                    raise BlockError("All YouTube Data API keys are out of quota", status_code=403) from exc
                if exc.code in _BLOCK_STATUS_CODES:
                    raise BlockError(f"YouTube Data API HTTP {exc.code} on {path}", status_code=exc.code) from exc
                raise

    def _known_video_ids(self, channel_id: str) -> set[str]:
        def _query() -> set[str]:
            cur = self.conn.cursor()
            try:
                cur.execute(
                    "SELECT video_id FROM bronze.bronze_event_youtube WHERE channel_id = %s AND video_id IS NOT NULL",
                    (channel_id,),
                )
                return {r[0] for r in cur.fetchall() if r and r[0]}
            finally:
                cur.close()

        return self._with_reconnect(_query)

    def _enrich_and_upsert(self, channel: ChannelRef, items: list[dict[str, Any]]) -> tuple[list[VideoCandidate], int]:
        if not items:
            return [], 0
        from scrapers.youtube.backfill_channel_from_api import _iso_duration_minutes, upsert_rows

        video_ids = [it["video_id"] for it in items if it.get("video_id")]
        meta: dict[str, dict[str, Any]] = {}
        units = 0
        for i in range(0, len(video_ids), 50):
            chunk = video_ids[i : i + 50]
            data, cost = self._api_get(
                "videos",
                {"part": "snippet,contentDetails", "id": ",".join(chunk)},
            )
            units += cost
            for entry in data.get("items") or []:
                sn = entry.get("snippet") or {}
                meta[entry["id"]] = {
                    "title": sn.get("title"),
                    "description": (sn.get("description") or "")[:5000],
                    "published_at": sn.get("publishedAt"),
                    "upcoming": sn.get("liveBroadcastContent") in _UNFINISHED_BROADCASTS,
                    "duration_minutes": _iso_duration_minutes(
                        (entry.get("contentDetails") or {}).get("duration")
                    ),
                }
        rows: list[dict[str, Any]] = []
        candidates: list[VideoCandidate] = []
        for it in items:
            vid = it["video_id"]
            m = meta.get(vid, {})
            title = m.get("title") or it.get("title") or ""
            published_at = m.get("published_at") or it.get("published_at")
            rows.append(
                {
                    "video_id": vid,
                    "title": title,
                    "description": m.get("description") or it.get("description") or "",
                    "published_at": published_at,
                    "duration_minutes": m.get("duration_minutes"),
                }
            )
            candidates.append(
                VideoCandidate(
                    video_id=vid,
                    channel_id=channel.channel_id,
                    title=title,
                    published_at=published_at,
                    jurisdiction_id=channel.jurisdiction_id,
                    jurisdiction_name=channel.jurisdiction_name,
                    jurisdiction_type=channel.jurisdiction_type,
                    state_code=channel.state_code,
                    upcoming=bool(m.get("upcoming")),
                    duration_minutes=m.get("duration_minutes"),
                )
            )
        state_code = (channel.state_code or "").strip().upper()
        self._with_reconnect(
            lambda: upsert_rows(
                self.conn,
                rows,
                jurisdiction_id=channel.jurisdiction_id or "unknown",
                jurisdiction_name=channel.jurisdiction_name or channel.channel_title or channel.channel_id,
                jurisdiction_type=channel.jurisdiction_type or "municipality",
                state_code=state_code,
                state=state_code,
                city=channel.jurisdiction_name or "",
                channel_id=channel.channel_id,
                channel_type=channel.channel_type or "municipal",
            )
        )
        return candidates, units

    def list_channels(self, states: Sequence[str] | None) -> list[ChannelRef]:
        from psycopg2.extras import RealDictCursor

        from scrapers.youtube import catalog_channels

        state_filter = [s.upper() for s in states] if states else None

        def _query() -> tuple[set[str], list[Any], list[Any]]:
            cur = self.conn.cursor(cursor_factory=RealDictCursor)
            try:
                excluded = set(catalog_channels.excluded_channel_ids(cur))
                sources = [
                    catalog_channels.registry_channel_rows(cur, states_filter=state_filter),
                    catalog_channels.stored_channel_rows(
                        cur, states_filter=state_filter, excluded=sorted(excluded)
                    ),
                ]
                catalog_only = catalog_channels.catalog_only_channel_rows(cur, states_filter=state_filter)
                return excluded, sources, catalog_only
            finally:
                cur.close()

        excluded, sources, catalog_only = self._with_reconnect(_query)
        # Last and unmerged, so these only add channels and never change which place a known one belongs to (#5659).
        merged = [*catalog_channels.merge_channel_rows(*sources), *catalog_channels.merge_channel_rows(catalog_only)]
        by_channel: dict[str, ChannelRef] = {}
        for place in merged:
            for ch in place.get("youtube_channels") or []:
                cid = (ch.get("channel_id") or "").strip()
                if not cid or cid in excluded or cid in by_channel:
                    continue
                by_channel[cid] = ChannelRef(
                    channel_id=cid,
                    jurisdiction_id=str(place.get("jurisdiction_id") or ""),
                    jurisdiction_name=str(place.get("jurisdiction_name") or ""),
                    jurisdiction_type=str(place.get("jurisdiction_type") or "municipality"),
                    state_code=str(place.get("state_code") or "").upper(),
                    channel_title=str(ch.get("channel_title") or ""),
                    channel_type=str(ch.get("channel_type") or "municipal"),
                )
        return [by_channel[cid] for cid in sorted(by_channel)]

    def load_states(self, channel_ids: Sequence[str]) -> dict[str, ChannelCrawlState]:
        return self._with_reconnect(lambda: load_crawl_states(self.conn, channel_ids))

    def check_channel_new_videos(
        self,
        channel: ChannelRef,
        state: ChannelCrawlState | None,
    ) -> NewCheckResult:
        del state  # First uploads page stops at videos we already hold.
        uploads_id = (
            "UU" + channel.channel_id[2:]
            if channel.channel_id.startswith("UC")
            else channel.channel_id
        )
        known = self._known_video_ids(channel.channel_id)
        # A channel with nothing stored is new here: keep its recent uploads, leave the rest to the history step (#5659).
        recent_from = None if known else datetime.now(UTC) - timedelta(days=FIRST_CHECK_DAYS)
        left_older = False
        data, units = self._api_get(
            "playlistItems",
            {
                "part": "snippet,contentDetails",
                "playlistId": uploads_id,
                "maxResults": "50",
            },
        )
        seen_dts: list[datetime] = []
        new_items: list[dict[str, Any]] = []
        hit_known = False
        for entry in data.get("items") or []:
            sn = entry.get("snippet") or {}
            vid = (sn.get("resourceId") or {}).get("videoId")
            if not vid:
                continue
            pub_dt = _parse_dt(sn.get("publishedAt"))
            if pub_dt is not None:
                seen_dts.append(pub_dt)
            if vid in known:
                hit_known = True
                break
            if recent_from is not None and (pub_dt is None or pub_dt < recent_from):
                left_older = True
                continue
            new_items.append(
                {
                    "video_id": vid,
                    "title": sn.get("title") or "",
                    "description": sn.get("description") or "",
                    "published_at": sn.get("publishedAt"),
                }
            )
        new_candidates, enrich_units = self._enrich_and_upsert(channel, new_items)
        # With older uploads left on this page there is no token to keep: the history step starts from this page.
        next_token = None if hit_known or left_older else data.get("nextPageToken")
        return NewCheckResult(
            new_videos=new_candidates,
            newest_listed_at=max(seen_dts) if seen_dts else None,
            oldest_listed_at=min(seen_dts) if seen_dts else None,
            api_units_used=units + enrich_units,
            initial_history_page_token=next_token,
            history_exhausted=(not hit_known and not left_older and not data.get("nextPageToken")),
        )

    def record_new_check(
        self,
        channel_id: str,
        *,
        checked_at: datetime,
        newest_listed_at: datetime | None,
        oldest_listed_at: datetime | None,
    ) -> None:
        self._with_reconnect(
            lambda: record_new_check(
                self.conn,
                channel_id,
                checked_at=checked_at,
                newest_listed_at=newest_listed_at,
                oldest_listed_at=oldest_listed_at,
            )
        )

    def _get_loader(self) -> Any:
        if self._loader is None:
            from scrapers.youtube.load_youtube_events_to_postgres import YouTubeEventsLoader

            self._loader = YouTubeEventsLoader(
                database_url=self.database_url,
                fetch_transcripts=True,
                cookies_file=self.cookies_file,
                use_ytdlp_fallback=False,
                ensure_schema_setup=False,
                write_policy_cache=self.policy_cache_dir is not None,
                policy_cache_dir=self.policy_cache_dir,
            )
        return self._loader

    def fetch_caption(self, video: VideoCandidate) -> bool:
        from scrapers.youtube.backfill_jurisdiction_transcripts import (
            is_rate_limited,
            upsert_bronze_transcript,
        )

        loader = self._get_loader()
        try:
            yt = loader.fetch_transcript(video.video_id)
        except Exception as exc:
            if is_rate_limited(exc) or is_block_error(exc):
                note_youtube_refusal(str(exc))
                raise BlockError(str(exc)) from exc
            raise
        if not yt or not (yt.get("raw_text") or "").strip():
            refusal = getattr(loader.last_caption_error, "reason", None)
            if type(loader.last_caption_error).__name__ == "YouTubeRequestFailed" and _BLOCK_CODE_RE.match(str(refusal)):
                # the loader stops on a 429 or a bot check by itself, but returns "no transcript" for a 403
                note_youtube_refusal(str(refusal))
                raise BlockError(f"YouTube refused the captions request: {refusal}") from loader.last_caption_error
            self._note_missing_caption(video, yt, loader.last_caption_error)
            return False
        self._with_reconnect(lambda: upsert_bronze_transcript(self.conn, video.video_id, yt))
        return True

    def _note_missing_caption(self, video: VideoCandidate, payload: Any, error: BaseException | None) -> None:
        """Remember a real "no captions" answer. A wrong record hides a meeting for a month, so unsure means no."""
        status = "no_captions"
        if error is None:
            if payload is None:
                return
        else:
            kind = type(error).__name__
            reason = str(getattr(error, "reason", None) or "")
            if any(phrase in str(error).lower() for phrase in _NOT_STARTED_PHRASES):
                raise UpcomingStreamError(f"{video.video_id} has not started") from error
            if kind == "VideoUnplayable" and (
                reason == _PRIVATE_REASON or reason.startswith(_CLOSED_ACCOUNT_REASON)
            ):
                status = "unavailable"
            elif kind not in _NO_CAPTION_CLASS_NAMES:
                return
        # A stream still live or just over also answers "no captions": only a video with a length is finished.
        if status == "no_captions" and (video.upcoming or not video.duration_minutes):
            return
        from scrapers.youtube.backfill_transcripts import record_transcript_unavailable

        self._with_reconnect(
            lambda: record_transcript_unavailable(
                self.conn,
                video.video_id,
                status=status,
                error=type(error).__name__ if error else "empty captions",
            )
        )

    def check_videos(self, videos: Sequence[VideoCandidate]) -> list[VideoCandidate]:
        """One ``videos`` call for up to 50 ids: flags the unfinished and saves the length of the finished.

        A video the API doesn't list (private, deleted) comes back unchanged.
        """
        from scrapers.youtube.backfill_channel_from_api import _iso_duration_minutes

        data, _ = self._api_get(
            "videos", {"part": "snippet,contentDetails", "id": ",".join(v.video_id for v in videos)}
        )
        entries = {entry["id"]: entry for entry in data.get("items") or []}
        checked: list[VideoCandidate] = []
        finished: list[tuple[int, str]] = []
        for video in videos:
            entry = entries.get(video.video_id) or {}
            if (entry.get("snippet") or {}).get("liveBroadcastContent") in _UNFINISHED_BROADCASTS:
                video = replace(video, upcoming=True)
            elif minutes := _iso_duration_minutes((entry.get("contentDetails") or {}).get("duration")):
                video = replace(video, duration_minutes=minutes)
                finished.append((minutes, video.video_id))
            checked.append(video)
        self._save_durations(finished)
        return checked

    def _save_durations(self, rows: list[tuple[int, str]]) -> None:
        if not rows:
            return

        def _write() -> None:
            cur = self.conn.cursor()
            try:
                for row in rows:
                    cur.execute(SAVE_DURATION_SQL, row)
                self.conn.commit()
            except Exception:
                try:
                    self.conn.rollback()
                except Exception as rb_exc:  # noqa: BLE001 - connection may already be closed
                    logger.debug("rollback skipped after error: {}", rb_exc)
                raise
            finally:
                cur.close()

        self._with_reconnect(_write)

    def _missing_captions_where(self, states: Sequence[str] | None) -> tuple[str, list[Any]]:
        from scrapers.youtube.backfill_jurisdiction_transcripts import GATED_CHANNEL_CLAUSE

        clause = f"""
            FROM bronze.bronze_event_youtube y
            LEFT JOIN bronze.bronze_event_youtube_transcript t ON t.video_id = y.video_id
            WHERE y.video_id IS NOT NULL
              AND BTRIM(COALESCE(y.video_url, '')) <> ''
              AND (t.video_id IS NULL OR COALESCE(t.has_transcript, FALSE) IS NOT TRUE)
              AND COALESCE(t.transcript_source, '') NOT LIKE 'tombstone:%%'
              {GATED_CHANNEL_CLAUSE}
        """
        params: list[Any] = []
        if states:
            clause += " AND y.state_code = ANY(%s)"
            params.append([s.upper() for s in states])
        return clause, params

    def _retry_queue_where(
        self,
        states: Sequence[str] | None,
        exclude_video_ids: set[str] | None,
        *,
        waiting: bool,
    ) -> tuple[str, list[Any]]:
        """Videos without captions that are (``waiting``) or aren't inside their retry window."""
        where, params = self._missing_captions_where(states)
        if exclude_video_ids:
            where += " AND NOT (y.video_id = ANY(%s::text[]))"
            params.append(sorted(exclude_video_ids))
        where += f" AND {'' if waiting else 'NOT '}{WAITING_RETRY_SQL}"
        params += [RECENT_UPLOAD_DAYS, RECENT_RETRY_DAYS, RETRY_DAYS]
        return where, params

    def list_missing_captions(
        self,
        states: Sequence[str] | None,
        *,
        exclude_video_ids: set[str] | None = None,
    ) -> list[VideoCandidate]:
        from psycopg2.extras import RealDictCursor

        where, params = self._retry_queue_where(states, exclude_video_ids, waiting=False)
        sql = (
            "SELECT y.video_id, y.channel_id, y.title, y.published_at, y.event_date::text AS event_date, "
            "y.jurisdiction_id, y.jurisdiction_name, y.jurisdiction_type, y.state_code, y.audio_file_path, "
            "y.duration_minutes "
            + where
        )
        def _query() -> list[Any]:
            cur = self.conn.cursor(cursor_factory=RealDictCursor)
            try:
                cur.execute(sql, params)
                return cur.fetchall()
            finally:
                cur.close()

        rows = self._with_reconnect(_query)
        return [
            VideoCandidate(
                video_id=str(r["video_id"]),
                channel_id=str(r.get("channel_id") or ""),
                title=str(r.get("title") or ""),
                published_at=r.get("published_at"),
                event_date=r.get("event_date"),
                jurisdiction_id=str(r.get("jurisdiction_id") or ""),
                jurisdiction_name=str(r.get("jurisdiction_name") or ""),
                jurisdiction_type=str(r.get("jurisdiction_type") or "municipality"),
                state_code=str(r.get("state_code") or "").upper(),
                audio_file_path=r.get("audio_file_path"),
                duration_minutes=r.get("duration_minutes"),
            )
            for r in rows
        ]

    def list_history_page(
        self,
        channel: ChannelRef,
        state: ChannelCrawlState | None,
    ) -> HistoryPageResult:
        uploads_id = (
            "UU" + channel.channel_id[2:]
            if channel.channel_id.startswith("UC")
            else channel.channel_id
        )
        params: dict[str, str] = {
            "part": "snippet,contentDetails",
            "playlistId": uploads_id,
            "maxResults": "50",
        }
        if state and state.history_page_token:
            params["pageToken"] = state.history_page_token
        data, units = self._api_get("playlistItems", params)
        seen_dts: list[datetime] = []
        items: list[dict[str, Any]] = []
        for entry in data.get("items") or []:
            sn = entry.get("snippet") or {}
            vid = (sn.get("resourceId") or {}).get("videoId")
            if not vid:
                continue
            pub_dt = _parse_dt(sn.get("publishedAt"))
            if pub_dt is not None:
                seen_dts.append(pub_dt)
            items.append(
                {
                    "video_id": vid,
                    "title": sn.get("title") or "",
                    "description": sn.get("description") or "",
                    "published_at": sn.get("publishedAt"),
                }
            )
        known = self._known_video_ids(channel.channel_id)
        missing_items = [it for it in items if it["video_id"] not in known]
        candidates, enrich_units = self._enrich_and_upsert(channel, missing_items)
        next_token = data.get("nextPageToken")
        return HistoryPageResult(
            videos_listed=len(candidates),
            oldest_listed_at=min(seen_dts) if seen_dts else None,
            next_page_token=next_token,
            history_done=not next_token,
            api_units_used=units + enrich_units,
        )

    def record_history_page(
        self,
        channel_id: str,
        *,
        oldest_listed_at: datetime | None,
        next_page_token: str | None,
        history_done: bool,
        updated_at: datetime,
    ) -> None:
        self._with_reconnect(
            lambda: record_history_page(
                self.conn,
                channel_id,
                oldest_listed_at=oldest_listed_at,
                next_page_token=next_page_token,
                history_done=history_done,
                updated_at=updated_at,
            )
        )

    def count_waiting_retry(self, states: Sequence[str] | None) -> int:
        return self._count(*self._retry_queue_where(states, None, waiting=True))

    def count_history_left(self, states: Sequence[str] | None) -> int:
        """Listed videos still without captions, upcoming and waiting-for-retry ones included.

        They have none yet, so they stay in the total and in ``projected_days_left``. It is not this pass's queue.
        """
        return self._count(*self._missing_captions_where(states))

    def _count(self, where: str, params: list[Any]) -> int:
        def _query() -> int:
            cur = self.conn.cursor()
            try:
                cur.execute("SELECT COUNT(*) " + where, params)
                row = cur.fetchone()
                return int(row[0]) if row else 0
            finally:
                cur.close()

        return self._with_reconnect(_query)

    def count_history_channels_left(self, states: Sequence[str] | None) -> int:
        channels = self.list_channels(states)
        if not channels:
            return 0
        state_map = self.load_states([c.channel_id for c in channels])
        return sum(1 for c in channels if not (state_map.get(c.channel_id) and state_map[c.channel_id].history_done))


def _resolve_database_url(explicit: str | None = None) -> str:
    url = (
        explicit
        or os.getenv("OPEN_NAVIGATOR_DATABASE_URL")
        or os.getenv("NEON_DATABASE_URL_DEV")
        or os.getenv("NEON_DATABASE_URL")
        or ""
    ).strip()
    if not url:
        raise RuntimeError(
            "No database URL configured: pass --database-url or set OPEN_NAVIGATOR_DATABASE_URL, "
            "NEON_DATABASE_URL_DEV, or NEON_DATABASE_URL."
        )
    return url


def _parse_states(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    codes = [s.strip().upper() for s in raw.split(",") if s.strip()]
    return codes or None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m scrapers.youtube.continuous",
        description=(
            "Continuous US YouTube meeting crawler: check every channel for new videos "
            "every N hours, fetch their captions, then work through history best-first."
        ),
    )
    parser.add_argument("--once", action="store_true", help="Run a single pass and exit.")
    parser.add_argument(
        "--pass-hours",
        type=float,
        default=DEFAULT_PASS_HOURS,
        help=f"Hours between new-video passes (default: {DEFAULT_PASS_HOURS:g}).",
    )
    parser.add_argument(
        "--states",
        default="",
        help="Comma-separated state codes (e.g. AL,GA). Default: all US states.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Plan the pass without calling YouTube or writing state.",
    )
    parser.add_argument(
        "--lock-path",
        default=str(DEFAULT_LOCK_PATH),
        help=f"Shared advisory lock path (default: {DEFAULT_LOCK_PATH}).",
    )
    parser.add_argument(
        "--wait-lock-seconds",
        type=float,
        default=0.0,
        help="Seconds to wait for the shared lock before exiting (default: 0, fail immediately).",
    )
    parser.add_argument(
        "--caption-delay",
        type=float,
        default=DEFAULT_CAPTION_DELAY_SECONDS,
        help=f"Seconds between caption requests (default: {DEFAULT_CAPTION_DELAY_SECONDS:g}).",
    )
    parser.add_argument(
        "--backoff-seconds",
        type=float,
        default=DEFAULT_BACKOFF_SECONDS,
        help=f"Seconds to back off on 403/429/block before pausing until next pass (default: {DEFAULT_BACKOFF_SECONDS:g}).",
    )
    parser.add_argument(
        "--history-api-budget",
        type=int,
        default=DEFAULT_HISTORY_API_BUDGET,
        help=f"Spare Data API units per pass for listing older uploads (default: {DEFAULT_HISTORY_API_BUDGET}).",
    )
    parser.add_argument(
        "--max-history-captions",
        type=int,
        default=None,
        help="Optional cap on history captions per pass (default: unlimited until next pass).",
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Postgres URL (defaults to OPEN_NAVIGATOR_DATABASE_URL / NEON_DATABASE_URL_DEV / NEON_DATABASE_URL).",
    )
    parser.add_argument(
        "--cookies",
        default=None,
        help="Optional Netscape youtube_cookies.txt path (defaults to YOUTUBE_COOKIES_FILE env var).",
    )
    parser.add_argument(
        "--no-wait-vpn",
        action="store_true",
        help="Exit with code 5 immediately when the VPN is down instead of waiting.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.pass_hours <= 0:
        parser.error("--pass-hours must be > 0")

    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    try:
        from core_lib.redact import install_log_redaction

        install_log_redaction()
    except ImportError:
        pass

    states = _parse_states(args.states)
    cookies_file = args.cookies or (os.getenv("YOUTUBE_COOKIES_FILE") or "").strip() or None

    try:
        with youtube_lock(args.lock_path, wait_seconds=args.wait_lock_seconds):
            db_url = _resolve_database_url(args.database_url)
            adapter = PostgresYouTubeAdapter(db_url, cookies_file=cookies_file)
            try:
                from scrapers.youtube.vpn_guard import wait_until_vpn_up

                run_loop(
                    adapter,
                    once=args.once,
                    states=states,
                    pass_hours=args.pass_hours,
                    dry_run=args.dry_run,
                    caption_delay_seconds=args.caption_delay,
                    backoff_seconds=args.backoff_seconds,
                    history_api_budget=args.history_api_budget,
                    max_history_captions=args.max_history_captions,
                    vpn_guard=require_vpn,
                    wait_for_vpn=None if args.no_wait_vpn else (lambda: wait_until_vpn_up("continuous YouTube crawler")),
                )
            finally:
                adapter.close()
    except LockHeldError as exc:
        logger.error("{}", exc)
        return LOCK_EXIT_CODE
    except VpnRequiredError as exc:
        logger.error("{}", exc)
        return VPN_EXIT_CODE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
