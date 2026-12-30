"""
YouTube / policy pipeline batch job status for the Data explorer React UI.

Reads from ``bronze.youtube_batch_job_runs`` (real-time). JSON files under
``data/cache/batch_jobs/`` are synced on read when the DB is empty.

Live updates: ``GET /api/batch-jobs/stream`` (Server-Sent Events).
"""
from __future__ import annotations

import asyncio
import fcntl
import json
import os
import re
import signal
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Literal, Optional

# A "running" launch that has produced no pipeline activity for this long is
# treated as stalled/timed-out, so the dashboard re-enables launching.
_LAUNCH_STALL_SECONDS = 3600
# Softer signal: warn on the dashboard well before the stall reap (#750).
_LAUNCH_WARN_SECONDS_DEFAULT = 900

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from loguru import logger
from pydantic import BaseModel, Field

from api.auth import require_admin
from api.batch_jobs.meeting_places import MeetingPlacesStatus, read_status
from api.routes.search_postgres import get_db_pool
from core_lib.redact import redact_secrets

from api.batch_jobs.cohorts import COHORT_NAMES, JURISDICTION_COHORTS

router = APIRouter(prefix="/batch-jobs", tags=["batch-jobs"])


def _launch_warn_seconds() -> float:
    raw = os.getenv("BATCH_JOB_LAUNCH_WARN_SECONDS", str(_LAUNCH_WARN_SECONDS_DEFAULT))
    try:
        return max(60.0, float(raw))
    except (TypeError, ValueError):
        return float(_LAUNCH_WARN_SECONDS_DEFAULT)


# Launch-log lines that mean YouTube traffic cannot leave through the VPN (#488 / #750).
_VPN_DOWN_RE = re.compile(
    r"Surfshark is off|VpnRequiredError|no VPN tunnel route",
    re.IGNORECASE,
)
# Gemini prepaid billing exhaustion in launch logs (#699) — not free-tier daily 429.
_BILLING_EXHAUSTED_RE = re.compile(
    r"402\s*RESOURCE_EXHAUSTED|prepayment credits are depleted|credits are depleted|"
    r"billing exhaustion \(402|billing exhausted \(402|ClientError:\s*402|prepaid credits depleted",
    re.IGNORECASE,
)


class BatchJobsTotals(BaseModel):
    batches: int = 0
    running: int = 0
    states: int = 0
    states_planned: int = 0
    states_started: int = 0
    states_completed: int = 0
    processed_jurisdictions: int = 0
    failed_jurisdictions: int = 0
    remaining_jurisdictions: int = 0
    videos_ok: int = 0
    videos_fail: int = 0
    videos_attempted: int = 0
    files_transcripts: int = 0
    files_transcripts_disk: int = 0
    transcript_hours: float = 0.0
    bronze_download_rows: int = 0
    files_analysis: int = 0
    files_reports: int = 0
    # Rolling 24h throughput from per-event bronze stamps (migration 083).
    files_analysis_recent: int = 0
    files_reports_recent: int = 0
    files_analysis_errors_recent: int = 0
    files_reports_errors_recent: int = 0
    # Most recent stamp per step (all time) for the "ago" cards.
    last_transcript_at: str = ""
    last_analysis_at: str = ""
    last_report_at: str = ""


class VideoResultModel(BaseModel):
    video_id: str
    title: str = ""
    status: str = "pending"
    error: str = ""
    transcript_source: str = ""
    finished_at: str = ""
    duration_seconds: float | None = None


class JurisdictionRunModel(BaseModel):
    state_code: str
    jurisdiction_id: str
    jurisdiction_name: str = ""
    status: str = "pending"
    started_at: str = ""
    finished_at: str = ""
    elapsed_seconds: float = 0
    exit_code: int = 0
    stats: Dict[str, int] = Field(default_factory=dict)
    videos: List[VideoResultModel] = Field(default_factory=list)
    file_counts: Dict[str, int] = Field(default_factory=dict)
    current_video_id: str = ""
    current_video_title: str = ""
    current_video_started_at: str = ""


class BatchJobModel(BaseModel):
    batch_id: str
    step: str
    status: str
    started_at: str = ""
    updated_at: str = ""
    finished_at: str = ""
    config: Dict[str, Any] = Field(default_factory=dict)
    summary: Dict[str, Any] = Field(default_factory=dict)
    jurisdictions: List[JurisdictionRunModel] = Field(default_factory=list)


class StageBreakdownEntry(BaseModel):
    # Per-entity split of a stage's coverage (e.g. discover: counties vs
    # municipalities). Entries sum back to the parent row's done/total.
    entity: str
    done: int = 0
    total: int = 0
    failed: int = 0
    # Transcripts only (#5706): what archive.org's fetch added in 24 hours, so the phone brief can leave it out.
    added_24h: int | None = None


class SpeakerSource(BaseModel):
    # Speaker step only (#5706): one place its labels come from. ``total`` is the meetings the source could cover,
    # ``schedule`` is ``nightly`` or ``one_run``. Counts only, never a speaker's name.
    key: str
    label: str
    done: int = 0
    total: int = 0
    added_24h: int = 0
    last_at: str = ""
    schedule: str = ""


class StageReportRow(BaseModel):
    # One (scope, stage) row. scope is a 2-letter state code or "ALL" (rollup).
    scope: str
    stage: str
    done: int = 0
    total: int = 0
    failed: int = 0
    # Discover only (#4228): ``failed`` split into places searched with nothing found and places not searched yet.
    searched_none: int = 0
    not_searched: int = 0
    # Discover only (#5149): a channel on file but no recent meetings (large cities Filter), and the places checked in
    # the last 24 hours under any Filter, which the ETA's pace uses.
    needs_channel: int = 0
    pace_search_24h: int = 0
    pace_site_24h: int = 0
    # Discover only (#4593): places whose search finished in the last 24 hours and since midnight Pacific, and the
    # ETA for ``not_searched`` at the last 24 hours' pace (api/batch_jobs/discover_eta.py). ``eta_hours`` is null
    # when there is no pace to go on, and ``eta_note`` says why.
    searched_24h: int = 0
    searched_today: int = 0
    # Discover only: distinct jurisdiction_ids whose first YouTube video landed in the last 24h.
    discover_found_24h: int | None = None
    # Rolling 24h additions returned on the ALL rollup row (videos, transcripts).
    added_24h: int | None = None
    # Discover only (#4686): free website/handle checks done, places waiting only for a YouTube search, and their ETAs.
    site_checked: int = 0
    waiting_for_search: int = 0
    site_checked_24h: int = 0
    site_eta_hours: float | None = None
    search_eta_hours: float | None = None
    rate_per_hour: float | None = None
    eta_hours: float | None = None
    eta_basis: str = ""
    eta_note: str = ""
    last_at: str = ""
    # Optional per-entity split (only populated for the discover stage today).
    breakdown: List[StageBreakdownEntry] = Field(default_factory=list)
    # Speaker step only (#5706): one line per place its labels come from.
    sources: List[SpeakerSource] = Field(default_factory=list)


class StageReport(BaseModel):
    states: List[str] = Field(default_factory=list)
    rows: List[StageReportRow] = Field(default_factory=list)
    # Per-stage cadence/last-file:
    # {stage: {avg_seconds, last_path, last_at, stale_seconds, effective_seconds}}.
    # effective_seconds = max(avg_seconds, stale_seconds) so /hr and ETA reflect a
    # stall in progress, not just the historical pace between completions.
    timing: Dict[str, Any] = Field(default_factory=dict)


class BatchJobsDashboardResponse(BaseModel):
    generated_at: str
    last_activity_at: str = ""
    totals: BatchJobsTotals
    batches: List[BatchJobModel]
    stage_report: StageReport = Field(default_factory=StageReport)
    source: str = "database"
    detail: str = "full"
    # True when this is the copy saved before the API restarted and new counts are running (#3903).
    from_saved: bool = False
    # True with from_saved when the last try at new counts failed.
    update_failed: bool = False


def _sanitize_dashboard_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce DB payloads so Pydantic response validation does not 500."""
    import math

    totals = payload.get("totals")
    if isinstance(totals, dict):
        th = totals.get("transcript_hours")
        if isinstance(th, float) and (math.isnan(th) or math.isinf(th)):
            totals["transcript_hours"] = 0.0

    for batch in payload.get("batches") or []:
        if not isinstance(batch, dict):
            continue
        for j in batch.get("jurisdictions") or []:
            if not isinstance(j, dict):
                continue
            raw_stats = j.get("stats")
            if isinstance(raw_stats, dict):
                clean: Dict[str, int] = {}
                for key, val in raw_stats.items():
                    try:
                        clean[str(key)] = int(val)
                    except (TypeError, ValueError):
                        continue
                j["stats"] = clean
            for field in ("elapsed_seconds",):
                try:
                    j[field] = float(j.get(field) or 0)
                except (TypeError, ValueError):
                    j[field] = 0.0
    return payload


def _parse_dashboard_cohort(cohort: Optional[str] = None) -> Optional[str]:
    """Normalize optional dashboard ``?cohort=`` (priority / data_centers scope stage_report)."""
    if cohort is None or not str(cohort).strip():
        return None
    c = str(cohort).strip().lower()
    if c not in COHORT_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"cohort must be one of {', '.join(COHORT_NAMES)}",
        )
    return c


async def _latest_dashboard_revision_async() -> Optional[str]:
    try:
        from api.batch_jobs.batch_job_db import latest_dashboard_revision

        return await asyncio.to_thread(latest_dashboard_revision)
    except Exception:
        return None


async def _load_dashboard_async(
    *,
    refresh_files: bool,
    enrich_bronze: bool,
    enrich_bronze_only_running: bool = False,
    detail: str = "full",
    batch_limit: int = 25,
    cohort: Optional[str] = None,
) -> Dict[str, Any]:
    return await asyncio.to_thread(
        _load_dashboard,
        refresh_files=refresh_files,
        enrich_bronze=enrich_bronze,
        enrich_bronze_only_running=enrich_bronze_only_running,
        detail=detail,
        batch_limit=batch_limit,
        cohort=cohort,
    )


def _load_dashboard(
    *,
    refresh_files: bool,
    enrich_bronze: bool,
    enrich_bronze_only_running: bool = False,
    detail: str = "full",
    batch_limit: int = 25,
    cohort: Optional[str] = None,
) -> Dict[str, Any]:
    from api.batch_jobs.batch_job_dashboard import (
        VideoPayloadMode,
        build_dashboard_data,
        build_dashboard_summary,
    )
    from api.batch_jobs.discover_eta import apply_discover_eta

    if detail == "summary":
        payload = build_dashboard_summary(limit=batch_limit, cohort=cohort)
    else:
        video_mode: VideoPayloadMode = "all" if detail == "full" else "running"
        payload = build_dashboard_data(
            refresh_files=refresh_files,
            enrich_bronze=enrich_bronze,
            enrich_bronze_only_running=enrich_bronze_only_running,
            batch_limit=batch_limit,
            video_mode=video_mode,
            cohort=cohort,
        )
    return apply_discover_eta(_sanitize_dashboard_payload(payload), _discover_quota_out_today())


@router.get("/stream", dependencies=[Depends(require_admin)])
async def stream_batch_jobs(
    refresh_files: bool = Query(False),
    enrich_bronze: bool = Query(
        False,
        description="When true, refresh transcript counts from bronze each tick (heavier)",
    ),
    cohort: Optional[str] = Query(
        None,
        description="Launch cohort; data_centers and large_cities scope stage_report to their places",
    ),
) -> StreamingResponse:
    """SSE stream of dashboard JSON; pushes when DB revision changes.

    Admin only (#3539): it queries every 1-3 s while open. The admin page reads it with fetch and the bearer token
    (web_app/src/api/batchJobs.ts openBatchJobsStream), since EventSource can't send an Authorization header.
    """
    cohort_norm = _parse_dashboard_cohort(cohort)

    async def event_generator() -> AsyncIterator[str]:
        last_rev: Optional[str] = None
        running_batches = 0
        last_push_mono = 0.0
        # Catalog/discover launches do not bump youtube_batch_job_runs, so a
        # revision-only stream freezes Last activity while those runs land
        # rows (#757 / #761). Refresh on a short interval when a launch PID is live.
        launch_refresh_seconds = 5.0
        loop = asyncio.get_running_loop()
        while True:
            rev = await _latest_dashboard_revision_async()
            launches_live = await asyncio.to_thread(_any_launch_pid_alive)
            now_mono = loop.time()
            due_for_launch = launches_live and (
                last_rev is None
                or (now_mono - last_push_mono) >= launch_refresh_seconds
            )

            if last_rev is None or rev != last_rev or due_for_launch:
                # Shared with GET /: opening the page used to run the slow counts twice at once (#3903).
                summary = await asyncio.shield(
                    _start_dashboard_load(
                        refresh_files=False,
                        enrich_bronze=False,
                        detail="summary",
                        batch_limit=25,
                        cohort=cohort_norm,
                    )
                )
                yield (
                    "event: summary\n"
                    f"data: {json.dumps(summary, ensure_ascii=False)}\n\n"
                )
                totals = summary.get("totals") or {}
                running_batches = int(totals.get("running") or 0)
                last_rev = rev
                last_push_mono = now_mono

            await asyncio.sleep(
                1.0 if (running_batches > 0 or launches_live) else 3.0
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# --- Dashboard response cache -------------------------------------------------
# The dashboard aggregates (especially the int_events_union transcript-coverage
# view) take ~30s, and the UI polls frequently — so without caching every poll
# re-runs the whole thing and competes with the analyze backfill's writes, the
# endpoint exceeds the client timeout, and the UI shows "empty response". Cache
# the assembled payload per param-set with a short TTL: single-flight (concurrent
# polls share one computation), stale-while-revalidate (serve the last result
# instantly and refresh in the background once stale), and shielded so a client
# disconnect still lets the in-flight computation finish and populate the cache —
# so the next "Retry load" hits it warm. Tune via BATCH_JOBS_DASHBOARD_TTL_SECONDS
# (default 20); set to 0 to disable caching.
_DASH_CACHE: Dict[tuple, tuple] = {}
_DASH_INFLIGHT: Dict[tuple, Any] = {}


def _dash_ttl() -> float:
    try:
        return max(0.0, float(os.environ.get("BATCH_JOBS_DASHBOARD_TTL_SECONDS", "20")))
    except ValueError:
        return 20.0


# The counts behind the summary take 10 to 20 seconds on a cold API, so the last summary per cohort is also kept on
# disk and answers the first request after a restart while new counts run (#3903).
_SAVED_VERSION = 1
_SAVED_MAX_AGE_SECONDS = 7 * 24 * 3600
_SAVE_EVERY_SECONDS = 60.0
_saved_at: Dict[str, float] = {}
_DASH_FAILED: set[Any] = set()  # requests whose last count failed


def _saved_summary_path(kwargs: Dict[str, Any]) -> Optional[Path]:
    """The saved copy for the request the page makes, or None for any other request."""
    if os.environ.get("BATCH_JOBS_SAVE_SUMMARY", "1").strip().lower() in ("0", "false", "no", "off"):
        return None
    if kwargs.get("detail") != "summary" or kwargs.get("refresh_files") or kwargs.get("enrich_bronze"):
        return None
    if kwargs.get("batch_limit") != 25:
        return None
    cohort = str(kwargs.get("cohort") or "default")
    if not re.fullmatch(r"[a-z_]+", cohort):
        return None
    return _repo_root() / "data" / "cache" / "batch_jobs" / f"dashboard_summary_{cohort}.json"


def _save_summary(kwargs: Dict[str, Any], payload: Dict[str, Any]) -> None:
    """Keep the summary for the next API start, at most once a minute. Never raises."""
    path = _saved_summary_path(kwargs)
    if path is None or not (payload.get("stage_report") or {}).get("rows"):
        return  # a failed count returns no rows: don't keep it over a good copy
    now = time.monotonic()
    if now - _saved_at.get(str(path), -_SAVE_EVERY_SECONDS) < _SAVE_EVERY_SECONDS:
        return
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps({"version": _SAVED_VERSION, "payload": payload}), encoding="utf-8")
        tmp.replace(path)
        _saved_at[str(path)] = now
    except (OSError, TypeError, ValueError) as exc:
        logger.warning("batch-jobs summary not saved: {!r}", exc)


def _read_saved_summary(kwargs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The saved summary marked ``from_saved``, or None when it is missing, damaged, outdated or over a week old."""
    path = _saved_summary_path(kwargs)
    if path is None:
        return None
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["version"] != _SAVED_VERSION:
            return None
        payload = {**saved["payload"], "from_saved": True}
        counted = datetime.fromisoformat(payload["generated_at"])
        age = (datetime.now(timezone.utc) - counted).total_seconds()
        BatchJobsDashboardResponse(**payload)
    except (OSError, KeyError, TypeError, ValueError):
        return None
    return payload if 0 <= age <= _SAVED_MAX_AGE_SECONDS else None


def _start_dashboard_load(**kwargs: Any) -> "asyncio.Task[Dict[str, Any]]":
    """The running load for these arguments, or a new one. Its result is cached and saved."""
    key = tuple(sorted(kwargs.items(), key=lambda kv: kv[0]))
    loop = asyncio.get_running_loop()
    task = _DASH_INFLIGHT.get(key)
    if task is not None and not task.done():
        return task

    async def _compute() -> Dict[str, Any]:
        try:
            payload = await _load_dashboard_async(**kwargs)
            _DASH_CACHE[key] = (loop.time(), payload)
            _DASH_FAILED.discard(key)
            await asyncio.to_thread(_save_summary, kwargs, payload)
            return payload
        finally:
            _DASH_INFLIGHT.pop(key, None)

    def _log_failure(done: "asyncio.Task[Dict[str, Any]]") -> None:
        if not done.cancelled() and done.exception() is not None:
            _DASH_FAILED.add(key)
            logger.warning("batch-jobs summary load failed: {!r}", done.exception())

    task = loop.create_task(_compute())
    task.add_done_callback(_log_failure)
    _DASH_INFLIGHT[key] = task
    return task


async def _load_dashboard_cached(**kwargs: Any) -> Dict[str, Any]:
    ttl = _dash_ttl()
    if ttl <= 0:
        return await _load_dashboard_async(**kwargs)

    key = tuple(sorted(kwargs.items(), key=lambda kv: kv[0]))
    loop = asyncio.get_running_loop()
    hit = _DASH_CACHE.get(key)
    if hit is not None and loop.time() - hit[0] < ttl:
        return hit[1]  # fresh

    task = _start_dashboard_load(**kwargs)
    if hit is not None:
        return hit[1]  # stale-while-revalidate: serve stale, refresh in background
    saved = await asyncio.to_thread(_read_saved_summary, kwargs)
    if saved is not None:
        return {**saved, "update_failed": key in _DASH_FAILED}
    # Cold cache: must wait for the first computation. Shield it so a client
    # timeout/disconnect doesn't cancel the work — it still caches for the retry.
    return await asyncio.shield(task)


@router.get("/", response_model=BatchJobsDashboardResponse)
@router.get("", response_model=BatchJobsDashboardResponse, include_in_schema=False)
async def list_batch_jobs(
    refresh_files: bool = Query(
        False,
        description="Scan policy cache on disk for analysis/report counts (slow)",
    ),
    enrich_bronze: bool = Query(
        False,
        description="Refresh transcript metrics from bronze (slow; stream uses lighter enrich)",
    ),
    detail: str = Query(
        "summary",
        description="summary = aggregates + batch list (default); standard/full load jurisdiction payloads (slow)",
    ),
    batch_limit: int = Query(25, ge=1, le=100),
    cohort: Optional[str] = Query(
        None,
        description="Launch cohort; data_centers and large_cities scope stage_report to their places",
    ),
) -> BatchJobsDashboardResponse:
    if detail not in ("summary", "standard", "full"):
        raise HTTPException(
            status_code=400,
            detail="detail must be summary, standard, or full",
        )
    cohort_norm = _parse_dashboard_cohort(cohort)
    try:
        payload = await _load_dashboard_cached(
            refresh_files=refresh_files,
            enrich_bronze=enrich_bronze,
            detail=detail,
            batch_limit=batch_limit,
            cohort=cohort_norm,
        )
        return BatchJobsDashboardResponse(**payload)
    except Exception as exc:
        logger.exception("batch-jobs dashboard failed")
        raise HTTPException(
            status_code=500,
            detail=f"Batch jobs dashboard failed: {exc}",
        ) from exc


# --- Re-kick: (re)launch a stopped pipeline run from the dashboard --------------
# Spawns the existing wrapper script as a detached subprocess. Hardened against
# misuse: a fixed argv (no shell), an allowlisted step, validated state codes, a
# single-run guard (won't double-launch), and an opt-out kill switch.
_LAUNCH_SCRIPT = "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
# Stage 0 (discover) runs a different, per-state script; the rest run the wrapper.
_DISCOVER_SCRIPT = "packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py"
# `backfill` runs the flat, mart-wide transcript sweep (reaches LocalView/union
# videos with no jurisdiction the per-jurisdiction `captions` loop never visits).
_BACKFILL_SCRIPT = "packages/scrapers/src/scrapers/youtube/backfill_transcripts.py"
# analyze / analyze-light are aliases (light Part 1). reports-* = Part 2 only.
# analyze-full / reports-full are opt-in and require full_filters (#755).
# Stages 1–5 started together by Run all (#763). Each is its own launch.json
# entry with its own log / Stop / VPN auto-resume — not a sequential chain.
# speaker-names (#4892): free, rules-only names for Open Publica speaker numbers; analyze-full also runs it first.
_RUN_ALL_PARALLEL_STEPS = (
    "discover",
    "catalog",
    "captions",
    "speaker-names",
    "analyze-light",
    "reports-light",
)
_LAUNCH_STEPS = (
    "discover",
    "catalog",
    "captions",
    "speaker-names",
    "backfill",
    "analyze",
    "analyze-light",
    "reports-light",
    "analyze-full",
    "reports-full",
    "each",
    "all",
)
_FULL_FILTER_STEPS = frozenset({"analyze-full", "reports-full"})
_FULL_FILTER_KEYS = frozenset({"has_decisions", "interestingness", "data_center"})
# Steps that talk to YouTube and must wait for the VPN tunnel before auto-resume (#752).
# speaker-names reads only the local warehouse: it never waits for the VPN.
_LAUNCH_STEPS_NEED_VPN = frozenset(_LAUNCH_STEPS) - {"speaker-names"}
_STATE_RE = re.compile(r"^[A-Z]{2}$")
_VPN_EXIT_CODE = 5
# A child that died without writing a numeric exit code (#3414). The first line
# is not an integer, so ``_read_exit_code`` stays None and the step stays
# ``vanished`` instead of looking like a clean finish.
_VANISHED_MARKER = "vanished"
_VANISHED_REASON = "process ended without an exit status"


def _auto_resume_enabled() -> bool:
    if not _launch_enabled():
        return False
    v = (os.getenv("BATCH_JOBS_AUTO_RESUME") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def _auto_resume_max() -> int:
    raw = os.getenv("BATCH_JOBS_AUTO_RESUME_MAX", "5")
    try:
        return max(0, min(20, int(raw)))
    except (TypeError, ValueError):
        return 5


def _vpn_tunnel_up_for_resume() -> bool:
    """Route-table only (no public-IP lookups) so the watchdog cannot hang (#752)."""
    try:
        from scrapers.youtube.vpn_guard import read_routes, vpn_required

        if not vpn_required():
            return True
        return bool(read_routes().tunnel_interface)
    except Exception as exc:
        logger.debug("vpn tunnel check for resume failed: {!r}", exc)
        return False


def _read_exit_record(meta: Dict[str, Any]) -> "tuple[Optional[int], str]":
    """``(numeric code, reason)``. A vanished marker has no numeric code."""
    path = Path(str(meta.get("exit_path") or ""))
    if not str(meta.get("exit_path") or "").strip() or not path.is_file():
        return None, ""
    try:
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    except OSError:
        return None, ""
    if not lines:
        return None, ""
    rest = lines[1] if len(lines) > 1 else ""
    if lines[0] == _VANISHED_MARKER:
        return None, rest or _VANISHED_REASON
    try:
        return int(lines[0]), rest
    except ValueError:
        return None, lines[0]


def _read_exit_code(meta: Dict[str, Any]) -> Optional[int]:
    code, _reason = _read_exit_record(meta)
    return code


def _exit_path_of(meta: Dict[str, Any]) -> Optional[Path]:
    raw = str(meta.get("exit_path") or "").strip()
    if raw:
        return Path(raw)
    log = str(meta.get("log") or "").strip()
    if not log:
        return None
    path = Path(log)
    if not path.is_absolute():
        path = _repo_root() / path
    if path.suffix != ".log":
        return None
    return path.with_suffix(".exit")


def _exit_file_is_vanished(path: Path) -> bool:
    try:
        first = path.read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        return False
    return first == _VANISHED_MARKER


def _mark_vanished_exit(meta: Dict[str, Any]) -> bool:
    """Write a vanished marker when the child left no ``.exit`` file."""
    if _pid_alive(meta.get("pid")):
        return False
    path = _exit_path_of(meta)
    if path is None or path.is_file():
        return False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{_VANISHED_MARKER}\n{_VANISHED_REASON}\n", encoding="utf-8")
    except OSError as exc:
        logger.warning(
            "could not write vanished exit step={}: {!r}", meta.get("step"), exc
        )
        return False
    meta["exit_path"] = str(path)
    logger.info(
        "wrote vanished exit step={} pid={} path={} reason={}",
        meta.get("step"),
        meta.get("pid"),
        path,
        _VANISHED_REASON,
    )
    return True


def _log_launch_drop(meta: Dict[str, Any], reason: str) -> None:
    logger.info(
        "dropping launch from launch.json step={} pid={} reason={}",
        meta.get("step") or "",
        meta.get("pid"),
        reason,
    )


def _drop_reason(meta: Dict[str, Any]) -> str:
    """Why a row is leaving ``launch.json`` (#3414)."""
    if meta.get("stopped"):
        return "stopped by the owner"
    if meta.get("auto_resume") is False:
        return "resume limit"
    return "process gone"


def _forget_dead_launch(meta: Dict[str, Any], *, mark_missing_exit: bool = True) -> None:
    """Record a missing exit, then log why this dead row is leaving the file."""
    if mark_missing_exit and not _pid_alive(meta.get("pid")):
        path = _exit_path_of(meta)
        if path is None or not path.is_file():
            _mark_vanished_exit(meta)
    _log_launch_drop(meta, _drop_reason(meta))


@contextmanager
def _launch_file_lock() -> Iterator[None]:
    """One writer at a time for ``launch.json``.

    Two status polls used to read the file, then each write its own copy, and
    the slower one dropped a launch the other had just resumed (#3414).
    """
    path = _launch_meta_path().with_name("launch.lock")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(path, "a+")
    except OSError as exc:
        logger.warning("launch lock unavailable: {!r}", exc)
        yield
        return
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _repo_root() -> Path:
    # api/routes/batch_jobs.py -> repo root
    return Path(__file__).resolve().parents[2]


def _launch_enabled() -> bool:
    # Opt-in: disabled unless BATCH_JOBS_ALLOW_LAUNCH is explicitly truthy on this
    # deploy (defaults off, matching deployments.py). The mutating endpoints are
    # additionally gated by require_admin.
    return os.getenv("BATCH_JOBS_ALLOW_LAUNCH", "0").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _launch_meta_path() -> Path:
    return _repo_root() / "data" / "cache" / "batch_jobs" / "launch.json"


def _read_launches() -> List[Dict[str, Any]]:
    """All tracked launches: list of {pid, step, states, started_at}."""
    try:
        data = json.loads(_launch_meta_path().read_text())
    except (OSError, ValueError, FileNotFoundError):
        return []
    if isinstance(data, dict):  # legacy single-launch file
        return [data]
    return [m for m in data if isinstance(m, dict)] if isinstance(data, list) else []


def _write_launches(launches: List[Dict[str, Any]]) -> None:
    try:
        _launch_meta_path().write_text(json.dumps(launches))
    except Exception:
        pass


def _pid_alive(pid: Any) -> bool:
    try:
        p = int(pid)
    except (TypeError, ValueError):
        return False
    try:
        os.kill(p, 0)  # signal 0 = exists (but zombies pass this too)
    except OSError:
        return False
    # A finished-but-unreaped child shows as a zombie ("Z"/"X"); treat it as dead
    # so a completed launch doesn't pin the dashboard at "running" forever.
    try:
        with open(f"/proc/{p}/stat") as fh:
            state = fh.read().split(") ", 1)[1][:1]
        if state in ("Z", "X"):
            try:
                os.waitpid(p, os.WNOHANG)  # reap if it's our child
            except (ChildProcessError, OSError):
                pass
            return False
    except (FileNotFoundError, IndexError):
        pass
    return True


def _any_launch_pid_alive() -> bool:
    """True when launch.json tracks a live catalog/discover/etc process (#761)."""
    try:
        return any(_pid_alive(m.get("pid")) for m in _read_launches())
    except Exception:
        return False


# Returned (by identity) when the totals query fails, so it is never cached (#3695).
_RUNTIME_FAILED: tuple[int, str] = (0, "")


def _dashboard_runtime() -> "tuple[int, str]":
    """(# running batch rows, freshest pipeline-activity ISO) in one DB hit."""
    try:
        from api.batch_jobs.batch_job_db import aggregate_dashboard_totals_from_db

        t = aggregate_dashboard_totals_from_db(limit=10) or {}
        running = int(t.get("running") or 0)
        freshest = max(
            str(t.get(k) or "")
            for k in (
                "last_activity_at",
                "last_transcript_at",
                "last_analysis_at",
                "last_report_at",
            )
        )
        return running, freshest
    except Exception:
        return _RUNTIME_FAILED


# Shared, short-lived copy of ``_dashboard_runtime`` (#3695). The totals query
# took 3-30 s on a loaded machine, and the page polls ``GET /launch`` every 4 s,
# so polls piled up and the page's 10 s timeout hid every Run button.
_RUNTIME_TTL_SECONDS = 15.0
# Older than this, even a caller that needn't wait gets fresh totals.
_RUNTIME_MAX_STALE_SECONDS = 300.0
_runtime_cache: dict[str, Any] = {"value": None, "at": 0.0, "gen": 0}
_runtime_task: asyncio.Task[tuple[int, str]] | None = None


def _reset_runtime_cache() -> None:
    """Forget the cached totals so the next poll asks the database again."""
    global _runtime_task
    _runtime_cache["value"] = None
    _runtime_cache["at"] = 0.0
    # A refresh already running belongs to the old generation and is dropped.
    _runtime_cache["gen"] = int(_runtime_cache.get("gen") or 0) + 1
    _runtime_task = None


async def _refresh_runtime() -> tuple[int, str]:
    gen = _runtime_cache.get("gen")
    value = await asyncio.to_thread(_dashboard_runtime)
    if value is not _RUNTIME_FAILED and _runtime_cache.get("gen") == gen:
        _runtime_cache["value"] = value
        _runtime_cache["at"] = time.monotonic()
    return value


async def _shared_dashboard_runtime(*, wait: bool) -> tuple[int, str]:
    """``_dashboard_runtime`` with one computation shared by overlapping calls.

    A fresh cached value (under ``_RUNTIME_TTL_SECONDS``) is returned at once.
    Otherwise one refresh runs and every caller that needs it awaits that same
    task. With ``wait=False`` a caller gets a stale value (up to
    ``_RUNTIME_MAX_STALE_SECONDS``) straight away while the refresh runs in the
    background; with nothing usable cached it still waits, so ``running``/``busy``
    are never guessed. A failed query is returned but never cached.
    """
    global _runtime_task
    cached = _runtime_cache.get("value")
    age = time.monotonic() - float(_runtime_cache["at"])
    if cached is not None and age < _RUNTIME_TTL_SECONDS:
        return cached
    loop = asyncio.get_running_loop()
    task = _runtime_task
    if task is None or task.done() or task.get_loop() is not loop:
        task = loop.create_task(_refresh_runtime())
        _runtime_task = task
    if cached is not None and not wait and age < _RUNTIME_MAX_STALE_SECONDS:
        return cached
    return await asyncio.shield(task)


def _iso_age_seconds(iso: str) -> Optional[float]:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).total_seconds()
    except Exception:
        return None


def _log_ts_to_utc_iso(ts: str) -> str:
    """Loguru/launch-header timestamp (local wall time, no offset) -> aware UTC ISO.

    Launch logs stamp lines in the machine's local time with no offset, while
    ``started_at`` is UTC with one. Comparing the two as strings let the UTC
    start always win, so discover's activity never followed its log and a busy
    run was reaped as "stalled" an hour after start (#1569).
    """
    if not ts:
        return ""
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.astimezone()  # naive -> machine local time
    return dt.astimezone(timezone.utc).isoformat()


def _latest_iso(*isos: str) -> str:
    """The latest of several ISO timestamps, compared as datetimes (not strings)."""
    best = ""
    best_dt: Optional[datetime] = None
    for iso in isos:
        if not iso:
            continue
        try:
            dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if best_dt is None or dt > best_dt:
            best, best_dt = iso, dt
    return best


def _latest_launch_log(step: str) -> Optional[Path]:
    log_dir = _repo_root() / "data" / "cache" / "batch_jobs"
    candidates = sorted(log_dir.glob(f"launch_{step}_*.log"), reverse=True)
    return candidates[0] if candidates else None


_OUTSIDE_NOTE = "started outside this page"


def _log_writer_pids(paths: List[Path]) -> Dict[Path, set[int]]:
    """The live processes holding each of ``paths`` open for writing; a path no process writes is left out (#3902).

    ``launch.json`` only knows jobs started from the page. A job started in a terminal still writes its log, so an open
    write handle is the evidence that it runs. Read handles (``tail -f``, this API) don't count. Without ``/proc`` the
    answer is none.
    """
    wanted: Dict[str, Path] = {}
    for path in paths:
        try:
            wanted[str(path.resolve())] = path
        except OSError:
            continue
    found: Dict[Path, set[int]] = {}
    if not wanted:
        return found
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return found
    for pid in pids:
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:  # gone, or another user's process
            continue
        for fd in fds:
            link = f"/proc/{pid}/fd/{fd}"
            try:
                hit = wanted.get(os.readlink(link))
                if hit is not None and os.lstat(link).st_mode & 0o200:
                    found.setdefault(hit, set()).add(int(pid))
            except OSError:
                continue
    return found


def _logs_with_live_writer(paths: List[Path]) -> set[Path]:
    """Which of ``paths`` a live process holds open for writing (#3902)."""
    return set(_log_writer_pids(paths))


def _outside_logs() -> Dict[str, Path]:
    """Each step's newest log that no live ``launch.json`` row covers and that has no exit code."""
    tracked = {str(m.get("step") or "") for m in _read_launches() if _pid_alive(m.get("pid"))}
    logs: Dict[str, Path] = {}
    for step in _LAUNCH_STEPS:
        log = None if step in tracked else _latest_launch_log(step)
        if log is None:
            continue
        exit_path = log.with_suffix(".exit")
        if not exit_path.is_file() or _exit_file_is_vanished(exit_path):
            logs[step] = log
    return logs


def _steps_running_outside() -> set[str]:
    """Steps whose newest log a live process is writing though no live ``launch.json`` row covers them (#3902)."""
    logs = _outside_logs()
    live = _logs_with_live_writer(list(logs.values()))
    return {step for step, log in logs.items() if log in live}


_OUTSIDE_STOP_WAIT_SECONDS = 10.0


def _stop_outside_step(step: str, sig: int) -> "tuple[List[int], bool]":
    """Stop a step started outside the page: ``(pids signalled, whether they all ended)`` (#4228).

    Only the processes writing the step's newest log are signalled, one by one: a job started in a terminal can share
    its process group with other work. This API is never one of them. The exit record is written once every writer is
    gone, so the page says it was stopped here and not that it vanished.
    """
    log = _outside_logs().get(step)
    if log is None:
        return [], True
    own = {os.getpid(), os.getppid()}

    def writers() -> set[int]:
        return _log_writer_pids([log]).get(log, set()) - own

    # Lowest pid first, so a driver script usually ends before the child it waits on and can't start the next one. A
    # child that still slips in is signalled on a later pass.
    signalled: List[int] = []
    deadline = time.monotonic() + _OUTSIDE_STOP_WAIT_SECONDS
    while live := writers():
        for pid in sorted(live - set(signalled)):
            logger.info("signalling outside job step={} pid={} sig={}", step, pid, signal.Signals(sig).name)
            signalled.append(pid)
            try:
                os.kill(pid, sig)
            except OSError as exc:
                logger.warning("could not signal outside job step={} pid={}: {}", step, pid, exc)
        if time.monotonic() >= deadline:
            return signalled, False
        time.sleep(0.25)
    if not signalled:
        return [], True
    try:
        log.with_suffix(".exit").write_text("143\nstopped from this page\n", encoding="utf-8")
    except OSError as exc:
        logger.warning("could not write the exit record for step={}: {}", step, exc)
    return signalled, True


_SEARCH_STOPPED_RE = re.compile(r"YouTube API search stopped until (.+?): every key is out")
_SEARCH_SKIPPED_RE = re.compile(r"YouTube API search was skipped \(quota\)")
_SEARCH_RESUMED_RE = re.compile(r"YouTube API search resumes")
_SEARCHES_USED_UP_NOTE = (
    "Today's YouTube searches are used up. It keeps reading government websites, and searches start again after"
    " midnight Pacific time."
)


def _discover_search_note(lines: List[str]) -> str:
    """Why a running Discover finds less: its YouTube searches are used up until the daily reset (#4228)."""
    for line in reversed(lines):
        if _SEARCH_RESUMED_RE.search(line):
            return ""
        if _SEARCH_SKIPPED_RE.search(line):
            return _SEARCHES_USED_UP_NOTE
        m = _SEARCH_STOPPED_RE.search(line)
        if m:
            try:
                until = datetime.fromisoformat(m.group(1))
            except ValueError:
                return _SEARCHES_USED_UP_NOTE
            if until.tzinfo is None:
                until = until.replace(tzinfo=timezone.utc)
            return _SEARCHES_USED_UP_NOTE if until > datetime.now(timezone.utc) else ""
    return ""


def _last_midnight_pacific() -> datetime:
    """The start of the YouTube quota day: the latest midnight in America/Los_Angeles, as an aware datetime."""
    from zoneinfo import ZoneInfo

    now = datetime.now(ZoneInfo("America/Los_Angeles"))
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _discover_quota_out_today() -> bool:
    """True when the newest Discover log says today's YouTube searches are used up (#4593).

    The log must have a line from today's quota day (since midnight Pacific): an old log saying the searches were used
    up says nothing about today. Reads only the log tail. This checks that the log's newest line is from today's
    quota day, not the quota-skip line itself: it relies on the scraper logging "YouTube API search resumes" on the
    first search after the reset, which clears ``_discover_search_note``.
    """
    log = _latest_launch_log("discover")
    if log is None:
        return False
    lines = _tail_lines(log, 2000)
    if not _discover_search_note(lines):
        return False
    _current, since = _parse_current(lines)
    iso = _log_ts_to_utc_iso(since)
    if not iso:
        return False
    try:
        return datetime.fromisoformat(iso) >= _last_midnight_pacific()
    except ValueError:
        return False


def _launch_log_signals(step: str, *, lines: int = 80) -> Dict[str, Any]:
    """Last activity + VPN / billing hints from the newest launch log for ``step``."""
    path = _latest_launch_log(step)
    if path is None:
        return {
            "last_at": "",
            "vpn_down": False,
            "billing_exhausted": False,
            "path": "",
        }
    tail = _tail_lines(path, lines)
    _current, since = _parse_current(tail)
    since = _log_ts_to_utc_iso(since)
    if not since:
        try:
            since = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
        except OSError:
            since = ""
    recent = tail[-40:]
    vpn_down = any(_VPN_DOWN_RE.search(ln or "") for ln in recent)
    billing_exhausted = any(_BILLING_EXHAUSTED_RE.search(ln or "") for ln in recent)
    return {
        "last_at": since,
        "vpn_down": vpn_down,
        "billing_exhausted": billing_exhausted,
        "path": str(path),
    }


def _launch_activity_iso(live: Dict[str, Any], freshest: str) -> str:
    """Best-effort 'last progress' for a live launch.

    Discover/backfill do not stamp ``youtube_batch_job_runs`` the way catalog/
    captions do, so unrelated analyze/transcript freshest must not hide a hung
    discover log (#750).
    """
    step = str(live.get("step") or "")
    started = str(live.get("started_at") or "")
    log_at = str(_launch_log_signals(step).get("last_at") or "")
    if step in ("discover", "backfill"):
        return _latest_iso(started, log_at)
    return _latest_iso(freshest or "", started, log_at)


def _launch_stalled(live: Dict[str, Any], freshest: str) -> bool:
    """A live launch with no activity (or none since it started) for over the
    stall window — i.e. stuck. ``freshest`` and ``started_at`` are UTC ISO."""
    last_seen = _launch_activity_iso(live, freshest)
    age = _iso_age_seconds(last_seen) if last_seen else None
    return age is not None and age > _LAUNCH_STALL_SECONDS


def _kill_launch(meta: Dict[str, Any], *, sig: int = signal.SIGTERM) -> None:
    """Best-effort signal to a launch's process group (SIGTERM by default).

    Launches start with ``start_new_session=True`` so the pid is its own process
    group leader; signalling the group reaches the whole pipeline subtree.
    """
    # Logged so a later "Terminated" / exit 143 can be matched to our sender (#3414).
    logger.info(
        "signalling launch step={} pid={} sig={}",
        meta.get("step"),
        meta.get("pid"),
        "SIGKILL" if sig == signal.SIGKILL else "SIGTERM",
    )
    try:
        os.killpg(os.getpgid(int(meta["pid"])), sig)
    except Exception:
        # Fall back to signalling just the pid if the group lookup fails.
        try:
            os.kill(int(meta["pid"]), sig)
        except Exception:
            pass


def _classify_launches(freshest: str) -> "tuple[List[Dict[str, Any]], List[Dict[str, Any]]]":
    """(running, stalled) metas among live launches; dead ones are ignored."""
    running: List[Dict[str, Any]] = []
    stalled: List[Dict[str, Any]] = []
    for m in _read_launches():
        if not _pid_alive(m.get("pid")):
            continue
        (stalled if _launch_stalled(m, freshest) else running).append(m)
    return running, stalled


class LaunchRequest(BaseModel):
    step: str = "analyze"
    states: List[str] = Field(default_factory=list)
    n: int = 10
    parallel: int = 4
    cohort: str = "priority"
    # Multi-select eligibility for analyze-full / reports-full (#755). OR semantics.
    full_filters: List[str] = Field(default_factory=list)
    # Last N days (#2988): only videos uploaded/held in the window, still capped at ``n`` per place.
    # Blank = no limit. Reaches the pipeline script as DAYS; discover and backfill ignore it.
    days: Optional[int] = Field(default=None, ge=1, le=365)


class LaunchStepStatus(BaseModel):
    """One launch step on ``GET /api/batch-jobs/launch`` (#3414)."""

    step: str
    state: Literal["running", "exited", "vanished"] = "running"
    ended_reason: str = ""
    last_line: str = ""
    last_at: str = ""
    # What the owner should know about a running step, in plain words (#4228): today, YouTube searches used up.
    note: str = ""
    # Discover while running (#4593), from its log tail: median seconds per place, and the last place it finished.
    seconds_per_place: float | None = None
    last_place: str = ""
    last_place_at: str = ""


class LaunchStatusResponse(BaseModel):
    enabled: bool
    busy: bool = False
    running: int = 0
    # Per-step concurrency: different steps may run at once; the same step may not.
    running_steps: List[str] = Field(default_factory=list)
    stalled_steps: List[str] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=lambda: list(_LAUNCH_STEPS))
    # Operator-facing stall / VPN / billing signals (#750 / #699).
    # ``warning`` is empty when idle.
    warning: str = ""
    vpn_down: bool = False
    billing_exhausted: bool = False
    inactive_seconds: Optional[float] = None
    # Steps the watchdog re-spawned on this status poll (#752).
    resumed_steps: List[str] = Field(default_factory=list)
    auto_resume_note: str = ""
    # Per step: running, exited (numeric code), or vanished (pid gone, no code).
    launch_steps: List[LaunchStepStatus] = Field(default_factory=list)


class LaunchResponse(BaseModel):
    launched: bool
    pid: Optional[int] = None
    step: str = ""
    states: List[str] = Field(default_factory=list)
    log: str = ""
    detail: str = ""


def _recent_log_flag(
    flag: str, *, max_age_seconds: float = 7200.0
) -> "tuple[bool, List[str]]":
    """True + matching steps when a recent launch log (even after PID exit) has ``flag``."""
    hits: List[str] = []
    for step in _LAUNCH_STEPS:
        signals = _launch_log_signals(step)
        if not signals.get(flag):
            continue
        age = _iso_age_seconds(str(signals.get("last_at") or ""))
        if age is not None and age <= max_age_seconds:
            hits.append(step)
    return bool(hits), hits


def _recent_log_vpn_down(*, max_age_seconds: float = 7200.0) -> bool:
    """True when a recent launch log (even after the PID exited) mentions VPN down."""
    hit, _steps = _recent_log_flag("vpn_down", max_age_seconds=max_age_seconds)
    return hit


def _launch_operator_signals(
    freshest: str,
    running: List[Dict[str, Any]],
    stalled: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build warning / vpn_down / billing_exhausted / inactive_seconds for the header."""
    warn_after = _launch_warn_seconds()
    warning = ""
    vpn_down = False
    billing_exhausted = False
    billing_steps: List[str] = []
    inactive_seconds: Optional[float] = None
    for m in (*running, *stalled):
        step = str(m.get("step") or "") or "pipeline"
        signals = _launch_log_signals(step)
        if signals.get("vpn_down"):
            vpn_down = True
        if signals.get("billing_exhausted"):
            billing_exhausted = True
            if step not in billing_steps:
                billing_steps.append(step)
        last_seen = _launch_activity_iso(m, freshest)
        age = _iso_age_seconds(last_seen) if last_seen else None
        if age is None:
            continue
        inactive_seconds = age if inactive_seconds is None else max(inactive_seconds, age)
        if age >= warn_after and not warning:
            mins = max(1, int(age // 60))
            warning = (
                f"{step}: no launch-log activity for {mins}m — "
                "job may be stuck (check VPN / Surfshark)."
            )
    # Process already exited after VpnRequiredError — still show the error for a while.
    if not vpn_down and _recent_log_vpn_down():
        vpn_down = True
    # Live tunnel wins over a stale Surfshark-off line: after reconnect the same
    # launch log still matches for up to two hours (#834).
    if vpn_down and _vpn_tunnel_up_for_resume():
        vpn_down = False
    if not billing_exhausted:
        recent_billing, recent_steps = _recent_log_flag("billing_exhausted")
        if recent_billing:
            billing_exhausted = True
            for s in recent_steps:
                if s not in billing_steps:
                    billing_steps.append(s)
    # Billing / VPN beat inactivity — operator must top up or reconnect (#699 / #750).
    if vpn_down:
        warning = (
            "VPN appears down (Surfshark off in launch log). "
            "Connect Surfshark and re-run."
            + (f" {warning}" if warning and "Surfshark off" not in warning else "")
        )
    elif billing_exhausted:
        steps = ", ".join(sorted(billing_steps)) or "analyze"
        warning = (
            f"{steps}: Gemini prepaid credits depleted (402). "
            "Top up at https://ai.studio/projects — this is not a free-tier daily wall "
            "and will not clear at midnight Pacific. Stop the run until billed."
        )
    elif stalled and not warning:
        steps = ", ".join(sorted({str(m.get("step") or "") for m in stalled} - {""})) or "pipeline"
        warning = f"{steps}: timed out (no activity >1h) — re-launch after fixing VPN/blockers."
    return {
        "warning": warning,
        "vpn_down": vpn_down,
        "billing_exhausted": billing_exhausted,
        "inactive_seconds": inactive_seconds,
    }


# #5149: a page launch leaves the smallest places to the nightly run, which searches every place, biggest first.
DISCOVER_MIN_POPULATION = 10_000


def _discover_argv(states: List[str], cohort: str) -> List[str]:
    """Argv for the Discover CLI (channel candidates). Raises ValueError if missing."""
    if not states:
        raise ValueError("discover requires at least one state.")
    target = _repo_root() / _DISCOVER_SCRIPT
    if not target.is_file():
        raise ValueError(f"discover script missing: {target}")
    import sys as _sys

    # --load: after each state CSV, catalog candidates so scraped bronze
    # youtube_channel_* / discovered_at update as loads land (#740).
    argv = [
        _sys.executable,
        str(target),
        "--states",
        ",".join(states),
        "--load",
    ]
    # #5149: the biggest places in every state first, and every website in a size band before its searches.
    argv += ["--order", "largest-first"]
    if cohort in JURISDICTION_COHORTS:
        # #5051: a place cohort (data centers, cities of 100,000+) limits the run to its places.
        argv += ["--cohort", cohort]
    else:
        argv += ["--min-population", str(DISCOVER_MIN_POPULATION)]
    return argv


def _normalize_full_filters(raw: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    seen: set[str] = set()
    for item in raw or []:
        key = str(item or "").strip().lower()
        if key not in _FULL_FILTER_KEYS or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def _shell_step_for_launch(step: str) -> str:
    """Map API launch step → shell wrapper argument."""
    if step in ("analyze", "analyze-light"):
        return "analyze-light"
    return step


def _build_launch_argv(
    step: str,
    *,
    states: List[str],
    cohort: str,
    n: int,
    parallel: int,
    full_filters: Optional[List[str]] = None,
    days: Optional[int] = None,
) -> "tuple[List[str], Dict[str, str]]":
    """Return (argv, env updates) for a pipeline step. Raises ValueError on bad paths."""
    import shlex

    root = _repo_root()
    # Drop exported bash completion functions. A broken BASH_FUNC_* (e.g.
    # _xinetd_services with an extglob pattern) is reimported by every child
    # `bash` and aborts the pipeline before the script runs — Run all then
    # looks like a no-op (#687).
    env = {k: v for k, v in os.environ.items() if not k.startswith("BASH_FUNC_")}
    env["COHORT"] = cohort
    env["STATES"] = ",".join(states)
    # DAYS is the window (#2988); never inherit one from the API's own environment.
    env.pop("DAYS", None)
    if days:
        env["DAYS"] = str(int(days))
    if step == "discover":
        return _discover_argv(states, cohort), env
    if step == "backfill":
        target = root / _BACKFILL_SCRIPT
        if not target.is_file():
            raise ValueError(f"backfill script missing: {target}")
        import sys as _sys

        backfill_limit = int(n or 0)
        argv = [_sys.executable, str(target)]
        if backfill_limit > 0:
            argv += ["--limit", str(min(backfill_limit, 100000))]
        if states:
            argv += ["--states", ",".join(states)]
        if cohort in JURISDICTION_COHORTS:
            argv += ["--cohort", cohort]
        return argv, env
    script = root / _LAUNCH_SCRIPT
    if not script.is_file():
        raise ValueError(f"launch script missing: {script}")
    env["BATCH_STATUS"] = "1"
    env["N"] = str(n)
    env["PARALLEL"] = str(parallel)
    filters = _normalize_full_filters(full_filters)
    if filters:
        env["FULL_FILTERS"] = ",".join(filters)
    analyze_like = {
        "analyze",
        "analyze-light",
        "reports-light",
        "analyze-full",
        "reports-full",
        "each",
        "all",
    }
    if cohort == "data_centers" and step in analyze_like:
        env.setdefault("SKIP_JEV_MEETING_BELOW", "0.6")
    # Run all = Discover → catalog → captions → analyze-light → reports-light (#755).
    # Discover is a separate Python CLI; the shell wrapper never ran it.
    if step == "all":
        disc = _discover_argv(states, cohort)
        disc_cmd = " ".join(shlex.quote(a) for a in disc)
        # --noprofile/--norc: don't load operator rc files; BASH_FUNC_* already stripped (#687).
        pipe_cmd = " ".join(
            shlex.quote(a)
            for a in ["bash", "--noprofile", "--norc", str(script), "all"]
        )
        chain = (
            f'echo "=== Discover (channel candidates) ==="; {disc_cmd}; '
            f'disc_ec=$?; '
            f'if [ "$disc_ec" -eq {_VPN_EXIT_CODE} ]; then '
            f'echo "Discover stopped: VPN required (exit {_VPN_EXIT_CODE})"; exit {_VPN_EXIT_CODE}; '
            f'fi; '
            f'if [ "$disc_ec" -ne 0 ]; then '
            f'echo "WARN: Discover exited $disc_ec — continuing to catalog"; '
            f'fi; '
            f'echo "=== Catalog → captions → analyze-light → reports-light ==="; '
            f'{pipe_cmd}; exit $?'
        )
        return ["bash", "--noprofile", "--norc", "-c", chain], env
    shell_step = _shell_step_for_launch(step)
    return ["bash", "--noprofile", "--norc", str(script), shell_step], env


def _launch_header_line(
    step: str, *, resume_count: int, states: List[str], cohort: str
) -> str:
    """First line of every launch log (#1569). Local wall time, like loguru lines."""
    import datetime as _dt

    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return (
        f"[launch] {now} step={step} resume={int(resume_count)} "
        f"states={len(states)} cohort={cohort or '-'}\n"
    )


def _spawn_launch(
    step: str,
    *,
    states: List[str],
    cohort: str,
    n: int,
    parallel: int,
    resume_count: int = 0,
    auto_resume: bool = True,
    full_filters: Optional[List[str]] = None,
    days: Optional[int] = None,
) -> Dict[str, Any]:
    """Start a detached launch and return its tracking meta (includes exit_path)."""
    import datetime as _dt
    import shlex

    filters = _normalize_full_filters(full_filters)
    argv, env = _build_launch_argv(
        step,
        states=states,
        cohort=cohort,
        n=n,
        parallel=parallel,
        full_filters=filters,
        days=days,
    )
    root = _repo_root()
    log_dir = root / "data" / "cache" / "batch_jobs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = log_dir / f"launch_{step}_{stamp}.log"
    exit_path = log_dir / f"launch_{step}_{stamp}.exit"
    # Record exit code so auto-resume can tell clean finish (0) from VPN (5) / crash.
    inner = " ".join(shlex.quote(a) for a in argv)
    exit_q = shlex.quote(str(exit_path))
    # EXIT trap covers SIGTERM to the wrapper itself, which otherwise skips the
    # echo and leaves no .exit file (#3414). A normal exit writes the code first;
    # the trap does not overwrite a file that is already there.
    wrapper = (
        f"ec=0; trap 'ec=$?; if [ ! -s {exit_q} ]; then printf \"%s\\n\" \"$ec\" > {exit_q}; fi' EXIT; "
        f"{inner}; ec=$?; printf \"%s\\n\" \"$ec\" > {exit_q}; exit \"$ec\""
    )
    logf = open(log_path, "ab")
    # Header first so a fresh (or auto-resumed) launch never shows an empty log
    # while Python imports and the VPN check run silently for ~30 s (#1569).
    logf.write(
        _launch_header_line(
            step, resume_count=resume_count, states=states, cohort=cohort
        ).encode("utf-8")
    )
    logf.flush()
    proc = subprocess.Popen(
        ["bash", "--noprofile", "--norc", "-c", wrapper],
        cwd=str(root),
        env=env,
        stdout=logf,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    return {
        "pid": proc.pid,
        "step": step,
        "states": list(states),
        "cohort": cohort,
        "n": int(n),
        "parallel": int(parallel),
        "full_filters": list(filters),
        "days": int(days) if days else None,
        "started_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "log": str(log_path.relative_to(root)),
        "exit_path": str(exit_path),
        "auto_resume": bool(auto_resume),
        "resume_count": int(resume_count),
        "stopped": False,
        "awaiting_vpn": False,
    }


def _maybe_auto_resume_launches(freshest: str) -> "tuple[List[str], str]":
    """Re-spawn dead/stalled auto-resume launches. Returns (resumed_steps, note)."""
    with _launch_file_lock():
        return _auto_resume_launches_locked(freshest)


def _auto_resume_launches_locked(freshest: str) -> "tuple[List[str], str]":
    launches = _read_launches()
    # A dead pid with no .exit file is vanished, whether or not we resume it.
    for m in launches:
        if _pid_alive(m.get("pid")):
            continue
        path = _exit_path_of(m)
        if path is not None and path.is_file():
            continue
        _mark_vanished_exit(m)
    if not _auto_resume_enabled():
        _write_launches(launches)
        return [], ""

    max_resumes = _auto_resume_max()
    vpn_up = _vpn_tunnel_up_for_resume()
    resumed: List[str] = []
    notes: List[str] = []
    kept: List[Dict[str, Any]] = []
    live_steps = {
        str(m.get("step") or "")
        for m in launches
        if _pid_alive(m.get("pid")) and not _launch_stalled(m, freshest)
    }

    for m in launches:
        step = str(m.get("step") or "")
        if m.get("stopped") or m.get("auto_resume") is False:
            # Drop operator-stopped / capped tombstones once the PID is gone.
            if _pid_alive(m.get("pid")):
                kept.append(m)
            else:
                _forget_dead_launch(m)
            continue

        alive = _pid_alive(m.get("pid"))
        stalled = alive and _launch_stalled(m, freshest)
        exit_code = _read_exit_code(m)

        if alive and not stalled:
            kept.append(m)
            continue

        if stalled:
            _kill_launch(m)
            alive = False

        # Clean successful finish — do not relaunch.
        if not alive and exit_code == 0:
            logger.info("launch finished ok step={} pid={} — not resuming", step, m.get("pid"))
            _log_launch_drop(m, "process gone")
            continue

        count = int(m.get("resume_count") or 0)
        if count >= max_resumes:
            notes.append(f"{step}: auto-resume cap ({max_resumes}) reached")
            _forget_dead_launch({**m, "auto_resume": False})
            continue

        needs_vpn = step in _LAUNCH_STEPS_NEED_VPN
        vpn_exit = exit_code == _VPN_EXIT_CODE
        log_vpn = bool(_launch_log_signals(step).get("vpn_down"))
        if needs_vpn and (vpn_exit or log_vpn or m.get("awaiting_vpn")) and not vpn_up:
            kept.append({**m, "pid": None, "awaiting_vpn": True})
            notes.append(f"{step}: waiting for VPN before auto-resume")
            continue

        if step in live_steps or step in resumed:
            kept.append({**m, "pid": None})
            continue

        try:
            new_meta = _spawn_launch(
                step,
                states=[str(s) for s in (m.get("states") or []) if str(s).strip()],
                cohort=str(m.get("cohort") or "priority"),
                n=int(m.get("n") or 10),
                parallel=int(m.get("parallel") or 1),
                resume_count=count + 1,
                auto_resume=True,
                full_filters=[
                    str(f) for f in (m.get("full_filters") or []) if str(f).strip()
                ],
                days=int(m["days"]) if m.get("days") else None,
            )
        except Exception as exc:
            logger.warning("auto-resume spawn failed step={}: {!r}", step, exc)
            kept.append({**m, "pid": None, "awaiting_vpn": bool(needs_vpn and not vpn_up)})
            notes.append(f"{step}: auto-resume failed ({exc})")
            continue

        logger.info(
            "auto-resumed launch step={} resume_count={} pid={}",
            step,
            new_meta.get("resume_count"),
            new_meta.get("pid"),
        )
        kept.append(new_meta)
        resumed.append(step)
        live_steps.add(step)

    _write_launches(kept)
    note = "; ".join(notes)
    if resumed:
        note = (
            f"Auto-resumed: {', '.join(resumed)}"
            + (f". {note}" if note else "")
        )
    return resumed, note


def _log_last_line_and_at(step: str) -> "tuple[str, str]":
    """Last real log line and its UTC time for one launch step."""
    last_line = ""
    path = _latest_launch_log(step)
    if path is not None:
        for ln in reversed(_tail_lines(path, 40)):
            text = ln.strip()
            if not text or text.startswith("[launch] ") or text == "Terminated":
                continue
            last_line = text[:300]
            break
    last_at = str(_launch_log_signals(step).get("last_at") or "")
    return last_line, last_at


def _ended_from_exit(
    path: Optional[Path], meta: Optional[Dict[str, Any]] = None
) -> "tuple[Literal['exited', 'vanished'], str]":
    """``state, ended_reason`` for a step whose pid is gone."""
    record = dict(meta or {})
    if path is not None and not str(record.get("exit_path") or "").strip():
        record["exit_path"] = str(path)
    missing = path is None or not path.is_file()
    if missing or (path is not None and _exit_file_is_vanished(path)):
        _code, reason = _read_exit_record(record) if not missing else (None, "")
        return "vanished", reason or _VANISHED_REASON
    if record.get("stopped"):
        return "exited", "stopped by the owner"
    code, reason = _read_exit_record(record)
    if code == 0:
        return "exited", "finished"
    if code == 143:
        return "exited", reason or f"terminated (exit {code})"
    if code is not None:
        return "exited", reason or f"exit {code}"
    return "vanished", reason or _VANISHED_REASON


def _launch_step_statuses() -> List[LaunchStepStatus]:
    """Per-step running / exited / vanished for the launch page (#3414).

    A step whose pid is gone and whose newest log has no numeric exit code is
    ``vanished``, including after ``launch.json`` has already dropped the row.
    """
    by_step: Dict[str, Dict[str, str]] = {}
    for m in _read_launches():
        step = str(m.get("step") or "")
        if not step:
            continue
        if _pid_alive(m.get("pid")):
            state, ended = "running", ""
        else:
            state, ended = _ended_from_exit(_exit_path_of(m), m)
        prev = by_step.get(step)
        if prev and prev["state"] == "running" and state != "running":
            continue
        by_step[step] = {"state": state, "ended_reason": ended}

    for step in _LAUNCH_STEPS:
        prev = by_step.get(step)
        if prev and prev["state"] == "running":
            continue
        log = _latest_launch_log(step)
        if log is None:
            continue
        exit_path = log.with_suffix(".exit")
        vanished_file = (not exit_path.is_file()) or _exit_file_is_vanished(exit_path)
        if prev and prev["state"] == "vanished":
            continue
        if vanished_file or prev is None:
            state, ended = _ended_from_exit(exit_path)
            if vanished_file and state != "vanished":
                state, ended = "vanished", _VANISHED_REASON
            if prev is not None and not vanished_file:
                continue
            by_step[step] = {"state": state, "ended_reason": ended}

    for step in _steps_running_outside():
        by_step[step] = {"state": "running", "ended_reason": _OUTSIDE_NOTE}

    from api.batch_jobs.discover_eta import discover_log_pace

    rows: List[LaunchStepStatus] = []
    for step in _LAUNCH_STEPS:
        item = by_step.get(step)
        if not item:
            continue
        last_line, last_at = _log_last_line_and_at(step)
        log = _latest_launch_log(step) if step == "discover" and item["state"] == "running" else None
        tail = _tail_lines(log, 2000) if log else []
        pace = discover_log_pace(tail) if tail else {}
        rows.append(
            LaunchStepStatus(
                step=step,
                state=item["state"],  # type: ignore[arg-type]
                ended_reason=item["ended_reason"],
                last_line=last_line,
                last_at=last_at,
                note=_discover_search_note(tail) if tail else "",
                seconds_per_place=pace.get("seconds_per_place"),
                last_place=str(pace.get("last_place") or ""),
                last_place_at=_log_ts_to_utc_iso(str(pace.get("last_place_at") or "")),
            )
        )
    # Read-only running status for the free nightly Gemini audio pass (#5392).
    # Intentionally kept out of _LAUNCH_STEPS so /launch and /stop never expose it.
    gemini_log = _repo_root() / "data" / "cache" / "gemini_free_daily" / "free_daily.log"
    if gemini_log.is_file() and gemini_log in _logs_with_live_writer([gemini_log]):
        try:
            last_at = datetime.fromtimestamp(gemini_log.stat().st_mtime, tz=timezone.utc).isoformat()
            last_lines = [ln.strip() for ln in _tail_lines(gemini_log, 20) if ln.strip()]
            raw_line = last_lines[-1] if last_lines else ""
            last_line = _API_KEY_RE.sub("<key>", raw_line)[:300]
        except OSError:
            last_at, last_line = "", ""
        rows.append(
            LaunchStepStatus(
                step="gemini-free-daily",
                state="running",
                ended_reason=_OUTSIDE_NOTE,
                last_line=last_line,
                last_at=last_at,
            )
        )
    return rows


def _replace_steps_locked(
    new_metas: List[Dict[str, Any]],
    replace_steps: set[str],
    freshest: str,
) -> None:
    """Write ``new_metas`` without clobbering other live launches (#3414)."""
    with _launch_file_lock():
        kept: List[Dict[str, Any]] = []
        for m in _read_launches():
            step = str(m.get("step") or "")
            alive = _pid_alive(m.get("pid"))
            stalled = alive and _launch_stalled(m, freshest)
            if step in replace_steps or not alive or stalled:
                if alive:
                    _kill_launch(m)
                    # Leave the .exit file to the wrapper trap; the next poll marks
                    # vanished only if that trap never ran.
                    _forget_dead_launch(m, mark_missing_exit=False)
                else:
                    _forget_dead_launch(m)
                continue
            kept.append(m)
        _write_launches(kept + list(new_metas))


@router.get("/launch", response_model=LaunchStatusResponse)
async def launch_status() -> LaunchStatusResponse:
    """Per-step running/stalled state for the dashboard's Run buttons."""
    # The freshest-activity time only matters to judge a live launch stalled.
    # With none alive, answer from the last totals and refresh behind (#3695).
    live = await asyncio.to_thread(_any_launch_pid_alive)
    running_rows, freshest = await _shared_dashboard_runtime(wait=live)
    resumed_steps, resume_note = await asyncio.to_thread(
        _maybe_auto_resume_launches, freshest
    )
    running, stalled = _classify_launches(freshest)
    running_steps = sorted({str(m.get("step") or "") for m in running} - {""})
    stalled_steps = sorted({str(m.get("step") or "") for m in stalled} - {""})
    signals = _launch_operator_signals(freshest, running, stalled)
    warning = str(signals.get("warning") or "")
    if resume_note and "waiting for VPN" in resume_note and not warning:
        warning = resume_note
    elif resume_note and resumed_steps:
        warning = (warning + " · " if warning else "") + resume_note
    launch_steps = await asyncio.to_thread(_launch_step_statuses)
    return LaunchStatusResponse(
        enabled=_launch_enabled(),
        running=running_rows,
        running_steps=running_steps,
        stalled_steps=stalled_steps,
        busy=running_rows > 0
        or bool(running_steps)
        or any(s.state == "running" for s in launch_steps),
        warning=warning,
        vpn_down=bool(signals.get("vpn_down")),
        billing_exhausted=bool(signals.get("billing_exhausted")),
        inactive_seconds=signals.get("inactive_seconds"),
        resumed_steps=resumed_steps,
        auto_resume_note=resume_note,
        launch_steps=launch_steps,
    )


@router.post(
    "/launch",
    response_model=LaunchResponse,
    dependencies=[Depends(require_admin)],
)
async def launch_pipeline(req: LaunchRequest) -> LaunchResponse:
    """(Re)launch a pipeline step. Refuses if a run is already active."""
    if not _launch_enabled():
        raise HTTPException(
            status_code=403, detail="Job launch disabled (set BATCH_JOBS_ALLOW_LAUNCH=1)."
        )
    step = (req.step or "").strip().lower()
    if step not in _LAUNCH_STEPS:
        raise HTTPException(status_code=400, detail=f"step must be one of {list(_LAUNCH_STEPS)}")
    full_filters = _normalize_full_filters(req.full_filters)
    if step in _FULL_FILTER_STEPS and not full_filters:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{step} requires a non-empty full_filters list "
                f"(one of {sorted(_FULL_FILTER_KEYS)})"
            ),
        )
    cohort = (req.cohort or "priority").strip().lower()
    if cohort not in COHORT_NAMES:
        raise HTTPException(
            status_code=400,
            detail=f"cohort must be one of {', '.join(COHORT_NAMES)}",
        )
    from api.batch_jobs.batch_job_db import get_db_connection
    from api.batch_jobs.cohorts import resolve_launch_states

    conn = None
    try:
        if cohort in JURISDICTION_COHORTS:
            conn = get_db_connection()
        states = resolve_launch_states(cohort, req.states or [], conn=conn)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if conn is not None:
            conn.close()
    bad = [s for s in states if not _STATE_RE.match(s)]
    if bad:
        raise HTTPException(status_code=400, detail=f"invalid state code(s): {bad}")
    if len(states) > 60:
        raise HTTPException(status_code=400, detail="too many states")
    n = max(1, min(2000, int(req.n or 10)))
    parallel = max(1, min(8, int(req.parallel or 1)))

    # Per-step guard: different steps may run concurrently; the same step (or a
    # full-pipeline run) may not overlap. Reap dead/stalled launches first.
    _, freshest = await _shared_dashboard_runtime(wait=True)
    kept: List[Dict[str, Any]] = []
    for m in _read_launches():
        if not _pid_alive(m.get("pid")):
            continue
        if _launch_stalled(m, freshest):
            _kill_launch(m)  # reap the stalled run, free the slot
            continue
        kept.append(m)
    running_steps = {str(m.get("step")) for m in kept}
    # A copy started in a terminal isn't in launch.json; don't start a second one (#3902).
    running_steps |= await asyncio.to_thread(_steps_running_outside)
    if (
        step in running_steps
        or (step in ("all", "each") and running_steps)
        or (running_steps & {"all", "each"})
    ):
        raise HTTPException(
            status_code=409,
            detail=f"A conflicting run is already active ({', '.join(sorted(running_steps))}).",
        )

    # Backfill: UI size picker sends n = 100/500/2000/4000, or 0 for "All".
    # Discover / wrapper steps still use the clamped n above.
    launch_n = int(req.n or 0) if step == "backfill" else n

    # Run all = five concurrent stage launches (#763), not one sequential chain.
    if step == "all":
        metas: List[Dict[str, Any]] = []
        try:
            for stage_step in _RUN_ALL_PARALLEL_STEPS:
                metas.append(
                    _spawn_launch(
                        stage_step,
                        states=states,
                        cohort=cohort,
                        n=launch_n,
                        parallel=parallel,
                        resume_count=0,
                        auto_resume=True,
                        full_filters=full_filters if stage_step in _FULL_FILTER_STEPS else None,
                        days=req.days,
                    )
                )
        except ValueError as exc:
            for m in metas:
                _kill_launch(m)
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            for m in metas:
                _kill_launch(m)
            logger.exception("pipeline Run all fan-out failed")
            raise HTTPException(status_code=500, detail=f"launch failed: {exc}") from exc

        fan_steps = set(_RUN_ALL_PARALLEL_STEPS) | {"all"}
        try:
            _replace_steps_locked(metas, fan_steps, freshest)
        except Exception:
            pass

        pids = [int(m["pid"]) for m in metas if m.get("pid") is not None]
        steps_started = [str(m.get("step") or "") for m in metas]
        logger.info(
            "launched Run all in parallel steps={} states={} n={} parallel={} pids={}",
            steps_started,
            states or "default",
            launch_n,
            parallel,
            pids,
        )
        return LaunchResponse(
            launched=True,
            pid=pids[0] if pids else None,
            step="all",
            states=states,
            log=str(metas[0].get("log") or "") if metas else "",
            detail=(
                f"Started stages 1–5 in parallel ({', '.join(steps_started)}; "
                f"pids {', '.join(str(p) for p in pids)}). "
                "Each stage has its own log and auto-resume (Stop all disables it)."
            ),
        )

    try:
        meta = _spawn_launch(
            step,
            states=states,
            cohort=cohort,
            n=launch_n,
            parallel=parallel,
            resume_count=0,
            auto_resume=True,
            full_filters=full_filters,
            days=req.days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("pipeline launch failed")
        raise HTTPException(status_code=500, detail=f"launch failed: {exc}") from exc

    try:
        # Drop prior tombstones for this step so a fresh Run replaces them.
        # Re-read under the lock so a status poll cannot clobber this pid.
        _replace_steps_locked([meta], {step}, freshest)
    except Exception:
        pass

    rel_log = str(meta.get("log") or "")
    logger.info(
        f"launched pipeline step={step} states={states or 'default'} "
        f"n={launch_n} days={req.days} parallel={parallel} pid={meta.get('pid')} log={rel_log} "
        f"auto_resume=1"
    )
    return LaunchResponse(
        launched=True,
        pid=int(meta["pid"]) if meta.get("pid") is not None else None,
        step=step,
        states=states,
        log=rel_log,
        detail=(
            f"Started '{step}' (pid {meta.get('pid')}). "
            "Auto-resume is on if it dies or stalls (Stop all disables it)."
        ),
    )


class LaunchPreviewState(BaseModel):
    state_code: str
    jurisdictions: int
    videos: int


class LaunchPreviewResponse(BaseModel):
    jurisdictions: int
    videos: int
    by_state: List[LaunchPreviewState] = Field(default_factory=list)


@router.get(
    "/launch-preview",
    response_model=LaunchPreviewResponse,
    dependencies=[Depends(require_admin)],
)
async def launch_preview_route(
    step: str = Query("analyze"),
    cohort: str = Query("priority"),
    states: Optional[str] = Query(None, description="Comma-separated state codes; blank = whole cohort"),
    n: int = Query(10, ge=1, le=2000),
    days: Optional[int] = Query(None, ge=1, le=365),
) -> LaunchPreviewResponse:
    """How many places and videos a launch would cover, before you click Launch (#2988).

    Read-only. Counts the newest ``n`` videos per place inside the ``days`` window with the same filters the
    steps use. Analyze-like steps count videos that already have captions; other steps count catalogued videos.
    """
    step = (step or "").strip().lower()
    if step not in _LAUNCH_STEPS:
        raise HTTPException(status_code=400, detail=f"step must be one of {list(_LAUNCH_STEPS)}")
    cohort = (cohort or "priority").strip().lower()
    if cohort not in COHORT_NAMES:
        raise HTTPException(
            status_code=400, detail=f"cohort must be one of {', '.join(COHORT_NAMES)}"
        )
    wanted = [s.strip().upper() for s in (states or "").split(",") if s.strip()]

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection
        from api.batch_jobs.cohorts import resolve_launch_states
        from api.batch_jobs.launch_preview import launch_preview
        from core_lib.db import resolve_target_database_url

        conn = get_db_connection()
        try:
            resolved = resolve_launch_states(cohort, wanted, conn=conn)
            bad = [s for s in resolved if not _STATE_RE.match(s)]
            if bad:
                raise ValueError(f"invalid state code(s): {bad}")
            return launch_preview(
                conn,
                step=step,
                states=resolved,
                cohort=cohort,
                n=n,
                days=days,
                database_url=resolve_target_database_url(),
            )
        finally:
            conn.close()

    try:
        data = await asyncio.to_thread(_run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return LaunchPreviewResponse(**data)


class StopRequest(BaseModel):
    # Stop only this step's launch(es); omit/empty to stop every running launch.
    step: Optional[str] = None
    # SIGTERM by default (lets the pipeline exit cleanly); force = SIGKILL.
    force: bool = False


class StopResponse(BaseModel):
    stopped: int = 0
    steps: List[str] = Field(default_factory=list)
    pids: List[int] = Field(default_factory=list)
    detail: str = ""


@router.post(
    "/launch/stop",
    response_model=StopResponse,
    dependencies=[Depends(require_admin)],
)
async def stop_pipeline(req: StopRequest) -> StopResponse:
    """Stop running pipeline launch(es). Signals the detached process group so the
    whole subtree exits. ``step`` targets one step; omit it to stop everything the page started. A step started
    outside the page stops only when it is named (#4228)."""
    if not _launch_enabled():
        raise HTTPException(
            status_code=403, detail="Job control disabled (set BATCH_JOBS_ALLOW_LAUNCH=1)."
        )
    step = (req.step or "").strip().lower()
    if step and step not in _LAUNCH_STEPS:
        raise HTTPException(status_code=400, detail=f"step must be one of {list(_LAUNCH_STEPS)}")
    sig = signal.SIGKILL if req.force else signal.SIGTERM

    def _do_stop() -> "tuple[List[str], List[int]]":
        with _launch_file_lock():
            return _do_stop_locked()

    def _do_stop_locked() -> "tuple[List[str], List[int]]":
        kept: List[Dict[str, Any]] = []
        stopped_steps: List[str] = []
        stopped_pids: List[int] = []
        for m in _read_launches():
            alive = _pid_alive(m.get("pid"))
            m_step = str(m.get("step") or "")
            if (alive or m.get("awaiting_vpn")) and (not step or m_step == step):
                if alive:
                    _kill_launch(m, sig=sig)
                    try:
                        stopped_pids.append(int(m["pid"]))
                    except (KeyError, TypeError, ValueError):
                        pass
                stopped_steps.append(m_step)
                # Tombstone: auto-resume must not revive an operator Stop (#752).
                kept.append(
                    {
                        **m,
                        "pid": None,
                        "auto_resume": False,
                        "stopped": True,
                        "awaiting_vpn": False,
                    }
                )
                continue
            if alive or m.get("awaiting_vpn"):
                kept.append(m)  # not targeted → keep tracking
                continue
            # finished (exit 0) / unreaped dead without awaiting_vpn → drop
            _forget_dead_launch(m)
        _write_launches(kept)
        return stopped_steps, stopped_pids

    stopped_steps, stopped_pids = await asyncio.to_thread(_do_stop)
    ended = True
    if step and not stopped_pids:
        outside_pids, ended = await asyncio.to_thread(_stop_outside_step, step, sig)
        if outside_pids:
            stopped_pids = outside_pids
            stopped_steps = [*stopped_steps, step]
    steps = sorted(set(s for s in stopped_steps if s))
    if not ended:
        return StopResponse(
            stopped=0,
            steps=steps,
            pids=stopped_pids,
            detail=f"Asked the {step} job to stop. It is still finishing its current work; press Stop again if it "
            "is still running in a minute.",
        )

    # Also clear orphan ``running`` batch rows so Run all re-enables (#742).
    # Stop may find no live PIDs (launch.json already empty) while
    # youtube_batch_job_runs still shows status=running.
    from api.batch_jobs.batch_job_db import cancel_running_batches

    cancelled_rows = await asyncio.to_thread(
        cancel_running_batches,
        reason="operator Stop all (#742)",
        step=step or None,
    )
    # The next poll must see the cleared rows, not the cached totals (#3695).
    _reset_runtime_cache()

    if not stopped_pids and not steps and cancelled_rows == 0:
        scope = f"step '{step}'" if step else "any step"
        return StopResponse(detail=f"No running launch found for {scope}.")
    how = "SIGKILL" if req.force else "SIGTERM"
    logger.info(
        f"stopped pipeline launches via {how}: steps={steps} pids={stopped_pids} "
        f"cancelled_rows={cancelled_rows}"
    )
    parts: List[str] = []
    if stopped_pids:
        parts.append(
            f"Stopped {len(stopped_pids)} launch(es) ({', '.join(steps) or 'unknown'}). "
            "Auto-resume disabled for those steps"
        )
    elif steps:
        parts.append(
            f"Stopped {len(steps)} queued launch(es) ({', '.join(steps)}). "
            "Auto-resume disabled for those steps"
        )
    if cancelled_rows:
        prefix = "cancelled" if parts else "Cancelled"
        parts.append(f"{prefix} {cancelled_rows} running batch row(s)")
    return StopResponse(
        stopped=len(steps),
        steps=steps,
        pids=stopped_pids,
        detail="; ".join(parts) + ". The dashboard will clear shortly.",
    )


# Lines worth showing as "current item" in a launch log (most recent wins).
_LOG_ITEM_RE = re.compile(
    r"(=== .*===|\[\d+/\d+\]|Calling gemini|Wrote |Analyz|Discover|Caption|catalog)",
    re.IGNORECASE,
)
_LOG_TS_RE = re.compile(r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?)")


def _tail_lines(path: Path, n: int) -> List[str]:
    try:
        # Read at most the last ~256 KiB so huge logs stay cheap.
        size = path.stat().st_size
        with open(path, "rb") as fh:
            if size > 262144:
                fh.seek(-262144, 2)
            data = fh.read()
        text = data.decode("utf-8", "replace")
        # A key a library printed into the file is blanked before it leaves the API (#882).
        return [redact_secrets(ln) for ln in text.splitlines()[-n:]]
    except Exception:
        return []


_LOG_STAMP_RE = re.compile(r"_(\d{8}_\d{6})\.log$")


def _log_started_at(path: Path) -> Optional[str]:
    """ISO start time from ``launch_<step>_YYYYMMDD_HHMMSS.log`` (local machine time, as ``_spawn_launch`` names it)."""
    m = _LOG_STAMP_RE.search(path.name)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S").astimezone().isoformat()
    except ValueError:
        return None


def _launch_log_liveness(path: Path) -> "tuple[bool, Optional[int], str]":
    """``(is_live, exit_code, ended_reason)`` for one launch log (#3967).

    Live when a page launch with a live pid owns the log, or a live process holds it open for writing (a run started
    in a terminal, #3902). Otherwise the run has ended, and the ``.exit`` file beside it says how.
    """
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    for meta in _read_launches():
        if not _pid_alive(meta.get("pid")):
            continue
        raw = str(meta.get("log") or "").strip()
        if not raw:
            continue
        owned = Path(raw)
        if not owned.is_absolute():
            owned = _repo_root() / owned
        try:
            if owned.resolve() == resolved:
                return True, None, ""
        except OSError:
            continue
    exit_path = path.with_suffix(".exit")
    if not exit_path.is_file() or _exit_file_is_vanished(exit_path):
        if path in _logs_with_live_writer([path]):
            return True, None, ""
    state, reason = _ended_from_exit(exit_path)
    code = _read_exit_code({"exit_path": str(exit_path)}) if state == "exited" else None
    return False, code, reason


def _parse_current(lines: List[str]) -> "tuple[str, str]":
    """(current item line, ISO timestamp of latest activity) from a log tail."""
    current = ""
    for ln in reversed(lines):
        if ln.strip() and _LOG_ITEM_RE.search(ln):
            current = ln.strip()
            break
    since = ""
    for ln in reversed(lines):
        m = _LOG_TS_RE.search(ln)
        if m:
            since = m.group(1).replace(" ", "T")
            break
    return current[:300], since


class LaunchLogResponse(BaseModel):
    step: str
    path: str = ""
    lines: List[str] = Field(default_factory=list)
    current: str = ""
    current_since: str = ""
    # Operator blocker from the log tail (#699) — e.g. Gemini 402 billing.
    blocker: Optional[str] = None
    # Whether this log belongs to a run that is still going (#3967). False for an ended run, so the page says
    # "Not running" above an old log instead of showing it as the live one.
    is_live: bool = False
    # When the run started, from the log's name (``launch_<step>_YYYYMMDD_HHMMSS.log``), as an ISO time.
    started_at: Optional[str] = None
    # Exit code from the ``.exit`` file beside the log; None while running or when the run left none.
    exit_code: Optional[int] = None
    # Plain reason the run ended ("finished", "exit 127", "process ended without an exit status"); "" while live.
    ended_reason: str = ""


_API_KEY_RE = re.compile(r"(AIza|AQ\.)[A-Za-z0-9_\-]+")


def _speakers_log(lines: int) -> LaunchLogResponse:
    """The daily speaker-labelled transcript job's own log. Its timer runs it; the page never launches it."""
    path = _repo_root() / "data" / "cache" / "gemini_free_daily" / "free_daily.log"
    if not path.is_file():
        return LaunchLogResponse(step="speakers")
    return LaunchLogResponse(
        step="speakers",
        path=str(path.relative_to(_repo_root())),
        lines=[_API_KEY_RE.sub("<key>", ln) for ln in _tail_lines(path, lines)],
        is_live=bool(_log_writer_pids([path])),
    )


@router.get(
    "/launch/log",
    response_model=LaunchLogResponse,
    dependencies=[Depends(require_admin)],
)
async def launch_log(
    step: str = Query(..., description="Pipeline step whose latest log to tail"),
    lines: int = Query(120, ge=1, le=1000),
) -> LaunchLogResponse:
    step = (step or "").strip().lower()
    if step == "speakers":
        return await asyncio.to_thread(_speakers_log, lines)
    # Read-only log tail for the free nightly Gemini audio pass (#3973).
    # Intentionally kept out of _LAUNCH_STEPS so /launch never exposes a paid Gemini run.
    if step == "gemini-free-daily":
        path = _repo_root() / "data" / "cache" / "gemini_free_daily" / "free_daily.log"

        def _read_free_daily() -> Optional[tuple[List[str], float]]:
            try:
                mtime = path.stat().st_mtime
            except OSError:
                return None
            return _tail_lines(path, lines), mtime

        res = await asyncio.to_thread(_read_free_daily)
        if res is None:
            return LaunchLogResponse(step=step)
        tail, mtime = res
        age_secs = max(0.0, time.time() - mtime)
        is_live = age_secs < 300
        return LaunchLogResponse(
            step=step,
            path=str(path.relative_to(_repo_root())),
            lines=tail,
            is_live=is_live,
            ended_reason="" if is_live else f"idle ({int(age_secs // 60)}m since last log line)",
        )
    if step not in _LAUNCH_STEPS:
        raise HTTPException(status_code=400, detail=f"step must be one of {list(_LAUNCH_STEPS)}")
    log_dir = _repo_root() / "data" / "cache" / "batch_jobs"
    candidates = sorted(log_dir.glob(f"launch_{step}_*.log"), reverse=True)
    if not candidates:
        return LaunchLogResponse(step=step)
    path = candidates[0]
    tail = await asyncio.to_thread(_tail_lines, path, lines)
    current, since = _parse_current(tail)
    blocker: Optional[str] = None
    recent = tail[-40:]
    if any(_BILLING_EXHAUSTED_RE.search(ln or "") for ln in recent):
        blocker = (
            "Gemini prepaid credits depleted (402). "
            "Top up at https://ai.studio/projects — not a free-tier daily wall."
        )
    elif any(_VPN_DOWN_RE.search(ln or "") for ln in recent):
        blocker = "VPN appears down (Surfshark off). Connect Surfshark and re-run."
    is_live, exit_code, ended_reason = await asyncio.to_thread(_launch_log_liveness, path)
    return LaunchLogResponse(
        step=step,
        path=str(path.relative_to(_repo_root())),
        lines=tail,
        current=current,
        current_since=since,
        blocker=blocker,
        is_live=is_live,
        started_at=_log_started_at(path),
        exit_code=exit_code,
        ended_reason=ended_reason,
    )


class BatchJurisdictionsResponse(BaseModel):
    batch_id: str
    state_code: str
    jurisdictions: List[JurisdictionRunModel] = Field(default_factory=list)


class FailedVideoRowModel(BaseModel):
    batch_id: str
    batch_step: str = ""
    state_code: str = ""
    jurisdiction_id: str = ""
    jurisdiction_name: str = ""
    video: VideoResultModel


class FailedVideosListResponse(BaseModel):
    rows: List[FailedVideoRowModel] = Field(default_factory=list)
    total_fail_in_summaries: int = 0
    truncated: bool = False


class CohortsResponse(BaseModel):
    large_cities: list[str] = []
    priority: List[str]
    data_centers: List[str]
    all: List[str]


@router.get("/cohorts", response_model=CohortsResponse)
async def list_cohorts() -> CohortsResponse:
    """State-code lists for the cities-of-100,000+, priority, data-center, and full-US launch cohorts."""
    from api.batch_jobs.batch_job_db import get_db_connection
    from api.batch_jobs.cohorts import cohort_state_codes

    def _load() -> CohortsResponse:
        conn = get_db_connection()
        try:
            return CohortsResponse(
                large_cities=cohort_state_codes("large_cities", conn=conn),
                priority=cohort_state_codes("priority"),
                data_centers=cohort_state_codes("data_centers", conn=conn),
                all=cohort_state_codes("all"),
            )
        finally:
            conn.close()

    try:
        return await asyncio.to_thread(_load)
    except Exception as exc:
        logger.exception("batch-jobs cohorts failed")
        raise HTTPException(
            status_code=500,
            detail=f"Batch jobs cohorts failed: {exc}",
        ) from exc


class SpendSplit(BaseModel):
    """A total by how it was paid (#4088). Free-tier calls cost 0, so they aren't listed."""

    credit_usd: float = 0
    paid_usd: float = 0
    unrecorded_usd: float = 0


class SpendTotal(BaseModel):
    """Spend over a window. ``cost_usd`` sums priced calls only; null when none were priced."""

    cost_usd: Optional[float] = None
    call_count: int = 0
    unpriced_call_count: int = 0
    failed_call_count: int = 0
    split: SpendSplit = Field(default_factory=SpendSplit)


class SpendTotals(BaseModel):
    today: SpendTotal
    last_7d: SpendTotal
    last_30d: SpendTotal


class SpendRow(BaseModel):
    usage_date: str
    stage: str
    model: str
    api_mode: str
    #: free_tier, credit, paid, or null when nobody has recorded how it was paid (#4088).
    paid_with: Optional[str] = None
    call_count: int
    cost_usd: Optional[float] = None
    unpriced_call_count: int
    failed_call_count: int = 0


class SpendResponse(BaseModel):
    as_of: Optional[str] = None
    totals: SpendTotals
    rows: List[SpendRow]


def _empty_spend() -> SpendResponse:
    return SpendResponse(
        as_of=None,
        totals=SpendTotals(today=SpendTotal(), last_7d=SpendTotal(), last_30d=SpendTotal()),
        rows=[],
    )


def _spend_total(row: Optional[tuple]) -> SpendTotal:
    # row = (cost, calls, unpriced, failed, credit, paid, unrecorded); a cost stays null when nothing was priced.
    if not row or row[1] is None:
        return SpendTotal()
    cost, calls, unpriced, failed, credit, paid, unrecorded = row
    return SpendTotal(
        cost_usd=float(cost) if cost is not None else None,
        call_count=int(calls or 0),
        unpriced_call_count=int(unpriced or 0),
        failed_call_count=int(failed or 0),
        split=SpendSplit(
            credit_usd=float(credit or 0), paid_usd=float(paid or 0), unrecorded_usd=float(unrecorded or 0)
        ),
    )


def load_spend(conn: Any, days: int) -> SpendResponse:
    """Read gold.llm_cost_daily and the last bronze load time. Missing tables give an empty result."""
    import psycopg2

    out = _empty_spend()
    cur = conn.cursor()
    try:
        cur.execute("SELECT max(called_at) FROM bronze.bronze_llm_call")
        ts = cur.fetchone()
        if ts and ts[0] is not None:
            out.as_of = ts[0].isoformat() if hasattr(ts[0], "isoformat") else str(ts[0])
    except psycopg2.errors.UndefinedTable:
        conn.rollback()
    try:
        totals: Dict[str, SpendTotal] = {}
        for key, span in (("today", 1), ("last_7d", 7), ("last_30d", 30)):
            cur.execute(
                "SELECT sum(billed_usd), sum(call_count), sum(unpriced_call_count), sum(failed_call_count), "
                "sum(billed_usd) FILTER (WHERE paid_with = 'credit'), "
                "sum(billed_usd) FILTER (WHERE paid_with = 'paid'), "
                "sum(billed_usd) FILTER (WHERE paid_with = '(none)') "
                "FROM gold.llm_cost_daily "
                "WHERE usage_date > (now() AT TIME ZONE 'UTC')::date - %s",
                (span,),
            )
            totals[key] = _spend_total(cur.fetchone())
        cur.execute(
            "SELECT usage_date, stage, model, api_mode, nullif(paid_with, '(none)'), sum(call_count), "
            "sum(billed_usd), sum(unpriced_call_count), sum(failed_call_count) "
            "FROM gold.llm_cost_daily "
            "WHERE usage_date > (now() AT TIME ZONE 'UTC')::date - %s "
            "GROUP BY usage_date, stage, model, api_mode, paid_with "
            "ORDER BY usage_date DESC, stage, model, api_mode, paid_with",
            (days,),
        )
        rows = [
            SpendRow(
                usage_date=str(r[0]), stage=r[1], model=r[2], api_mode=r[3],
                paid_with=r[4],
                call_count=int(r[5] or 0),
                cost_usd=float(r[6]) if r[6] is not None else None,
                unpriced_call_count=int(r[7] or 0),
                failed_call_count=int(r[8] or 0),
            )
            for r in cur.fetchall()
        ]
    except psycopg2.errors.UndefinedTable:
        conn.rollback()
        return out
    return SpendResponse(as_of=out.as_of, totals=SpendTotals(**totals), rows=rows)


@router.get(
    "/spend",
    response_model=SpendResponse,
    dependencies=[Depends(require_admin)],
)
async def spend_route(
    days: int = Query(30, ge=1, le=365, description="Days of by-stage rows to return"),
) -> SpendResponse:
    """Model spend from ``gold.llm_cost_daily`` (admin, #2073).

    ``cost_usd`` is what was billed: 0 on a free-tier key, null when unknown, never a guess. Totals report the
    calls with no price and the calls that failed beside it, and split the cost by how it was paid (#4088). ``as_of`` is the newest ``called_at`` in ``bronze.bronze_llm_call``.
    """
    from api.batch_jobs.batch_job_db import get_db_connection

    def _run() -> SpendResponse:
        conn = get_db_connection()
        try:
            return load_spend(conn, days)
        finally:
            conn.close()

    try:
        return await asyncio.to_thread(_run)
    except Exception as exc:
        logger.exception("batch-jobs spend failed")
        raise HTTPException(status_code=500, detail=f"Batch jobs spend failed: {exc}") from exc


class BudgetLine(BaseModel):
    model: str
    call_count: int
    unpriced_call_count: int
    spent_usd: float
    limit_usd: Optional[float] = None


class BudgetResponse(BaseModel):
    month: str
    day: str
    daily_limit_usd: float
    daily_spent_usd: float
    paid_jobs_blocked: bool
    blocked_by: List[str] = []
    lines: List[BudgetLine]
    total: BudgetLine


@router.get(
    "/llm-budget",
    response_model=BudgetResponse,
    dependencies=[Depends(require_admin)],
)
async def llm_budget_route() -> BudgetResponse:
    """Today's model spend against the daily budget, and this month's per model against its limit (admin, #3031).

    Read from this machine's usage logs (``llm.usage.budget``), the same numbers the batch jobs' budget guard
    checks before a paid call. ``daily_limit_usd`` 0 (the default) means paid jobs refuse to start. A call with no
    sourced price is counted in ``unpriced_call_count``, never priced at a guess. ``month`` and ``day`` are UTC
    ISO strings.
    """
    from llm.usage.budget import budget_summary

    try:
        return BudgetResponse(**(await asyncio.to_thread(budget_summary)))
    except Exception as exc:
        logger.exception("batch-jobs llm budget failed")
        raise HTTPException(status_code=500, detail=f"Batch jobs budget failed: {exc}") from exc


@router.get("/meeting-places", response_model=MeetingPlacesStatus, dependencies=[Depends(require_admin)])
async def meeting_places_route() -> MeetingPlacesStatus:
    """Meetings read, places found, places with a tract and model cost for the meeting-places job (admin, #5463)."""
    try:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return await read_status(conn)
    except Exception as exc:
        logger.warning("batch-jobs meeting places failed ({})", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Meeting places status is unavailable.") from None


@router.get("/failed-videos", response_model=FailedVideosListResponse)
async def list_failed_videos(
    batch_id: Optional[str] = Query(
        None, description="Limit to one batch; omit for recent batches combined"
    ),
    limit: int = Query(500, ge=1, le=2000),
    batch_limit: int = Query(25, ge=1, le=100),
) -> FailedVideosListResponse:
    """Per-video failure log extracted from batch payloads (not summary counts only)."""
    from api.batch_jobs.batch_job_db import list_failed_videos_from_db

    try:
        payload = await asyncio.to_thread(
            list_failed_videos_from_db,
            batch_id=batch_id,
            limit=limit,
            batch_limit=batch_limit,
        )
    except Exception as exc:
        logger.exception("list failed videos failed")
        raise HTTPException(
            status_code=500,
            detail=f"Failed videos list failed: {exc}",
        ) from exc
    rows = payload.get("rows") or []
    return FailedVideosListResponse(
        rows=[FailedVideoRowModel(**r) for r in rows],
        total_fail_in_summaries=int(payload.get("total_fail_in_summaries") or 0),
        truncated=bool(payload.get("truncated")),
    )


class FailureReasonItem(BaseModel):
    reason: str
    reason_id: str = ""
    count: int
    example: str = ""
    example_video_id: Optional[str] = None


class FailureReasonGroup(BaseModel):
    key: str
    label: str
    advice: str
    retryable: bool = False
    # How (#1574): caption_retry (the Retry button), rerun_cli (a billed re-run, re-queued from the CLI),
    # restamp_cli (fixed in code; a free restamp from the saved file), or "" when nothing can be retried.
    retry_how: str = ""
    count: int
    reasons: List[FailureReasonItem] = Field(default_factory=list)


class FailureReasonsResponse(BaseModel):
    stage: str
    cohort: str
    state: str = ""
    total: int = 0
    truncated: bool = False
    groups: List[FailureReasonGroup] = Field(default_factory=list)


class FailureRow(BaseModel):
    video_id: str
    title: str = ""
    jurisdiction_id: str = ""
    jurisdiction_name: str = ""
    state_code: str = ""
    error: str = ""


class FailureRowsResponse(BaseModel):
    stage: str
    reason_id: str = ""
    total: int = 0
    rows: List[FailureRow] = Field(default_factory=list)


def _failure_stage(stage: str, *, retry: bool = False) -> str:
    """A stage the failure pages can read (#1553: every stage with a failed badge). A retry only releases caption fetches
    from their cooldown, so it accepts the caption stages alone; re-running an analysis is billed and never done here."""
    from api.batch_jobs.failure_reasons import GRID_STAGES, STAGES

    allowed = STAGES if retry else GRID_STAGES
    st = (stage or "").strip().lower()
    if st not in allowed:
        raise HTTPException(
            status_code=422,
            detail=f"No failure {'retry' if retry else 'breakdown'} for stage {stage!r}; supported: {', '.join(allowed)}",
        )
    return st


@router.get("/failure-reasons", response_model=FailureReasonsResponse)
async def list_failure_reasons(
    stage: str = Query("transcripts", description="videos, transcripts, analyses_light, reports_light, analyses_full or reports_full"),
    cohort: Optional[str] = Query(None, description="all | large_cities | priority | data_centers"),
    state: Optional[str] = Query(None, description="2-letter state code; omit for the whole cohort"),
) -> FailureReasonsResponse:
    """Failed videos for a stage, grouped by the reason stored in that stage's error column (#792, #1553).

    The group counts sum to ``total``, which is the number on the stage row's failed badge for the
    same cohort and state.
    """
    st = _failure_stage(stage)
    from api.batch_jobs.failure_reasons import failure_reasons

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection

        with get_db_connection() as conn:
            return failure_reasons(conn, stage=st, cohort=cohort, state=state)

    try:
        payload = await asyncio.to_thread(_run)
    except Exception as exc:
        logger.exception("failure reasons failed")
        raise HTTPException(status_code=500, detail=f"Failure reasons failed: {exc}") from exc
    return FailureReasonsResponse(**payload)


@router.get("/failures", response_model=FailureRowsResponse)
async def list_failures(
    reason_id: str = Query(
        ..., pattern=r"^[0-9a-f]{32}$", description="A reason_id, as returned by /failure-reasons"
    ),
    stage: str = Query("transcripts"),
    cohort: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> FailureRowsResponse:
    """The failed videos behind one reason (paged)."""
    st = _failure_stage(stage)
    from api.batch_jobs.failure_reasons import failure_rows

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection

        with get_db_connection() as conn:
            return failure_rows(
                conn, stage=st, cohort=cohort, state=state, reason_id=reason_id, limit=limit, offset=offset
            )

    try:
        payload = await asyncio.to_thread(_run)
    except Exception as exc:
        logger.exception("failure rows failed")
        raise HTTPException(status_code=500, detail=f"Failure rows failed: {exc}") from exc
    return FailureRowsResponse(**payload)


class FailureGridColumn(BaseModel):
    key: str
    label: str
    sortable: bool = False


class FailureGridRow(BaseModel):
    video_id: str = ""
    title: str = ""
    jurisdiction_id: str = ""
    jurisdiction_name: str = ""
    state_code: str = ""
    channel_id: str = ""
    channel_url: str = ""
    event_date: str = ""
    meeting_type: str = ""
    error: str = ""
    group: str = ""
    group_label: str = ""
    advice: str = ""
    retryable: bool = False
    retry_how: str = ""
    last_updated: str = ""
    event_id: str = ""


class FailureGridResponse(BaseModel):
    stage: str
    cohort: str
    state: str = ""
    error_column: str = ""
    where_to_look: str = ""
    total: int = 0
    columns: List[FailureGridColumn] = Field(default_factory=list)
    rows: List[FailureGridRow] = Field(default_factory=list)


@router.get("/failure-grid", response_model=FailureGridResponse)
async def failure_grid_route(
    stage: str = Query("transcripts", description="videos, transcripts, analyses_light, reports_light, analyses_full or reports_full"),
    cohort: Optional[str] = Query(None, description="all | large_cities | priority | data_centers"),
    state: Optional[str] = Query(None, description="2-letter state code; omit for the whole cohort"),
    q: Optional[str] = Query(None, max_length=200, description="Text search over title, video id, jurisdiction and error"),
    group: Optional[str] = Query(None, description="Reason group key, e.g. rate_limit"),
    sort: str = Query("last_updated", description="video_id, title, state_code, jurisdiction_name, error, last_updated, event_date or meeting_type"),
    dir: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> FailureGridResponse:
    """Failed items for any stage, sortable and pageable (#800).

    ``total`` equals the failed badge on the stage row for the same cohort and state when no ``q``
    or ``group`` is set. The sort key comes from a fixed allow-list; no request text reaches SQL.
    """
    from api.batch_jobs.failure_reasons import GRID_STAGES, failure_grid

    st = (stage or "").strip().lower()
    if st not in GRID_STAGES:
        raise HTTPException(status_code=422, detail=f"Unknown stage {stage!r}; supported: {', '.join(GRID_STAGES)}")

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection

        with get_db_connection() as conn:
            return failure_grid(
                conn, stage=st, cohort=cohort, state=state, q=q, group=group,
                sort=sort, direction=dir, limit=limit, offset=offset,
            )

    try:
        payload = await asyncio.to_thread(_run)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("failure grid failed")
        raise HTTPException(status_code=500, detail=f"Failure grid failed: {exc}") from exc
    return FailureGridResponse(**payload)


class DiscoverMissRow(BaseModel):
    jurisdiction_id: str = ""
    geoid: str = ""
    state_code: str = ""
    name: str = ""
    entity: str = ""
    website_url: str = ""
    status: str = ""
    last_checked_at: str = ""
    discovered_at: str = ""
    candidate_count: int = 0
    checks_count: int = 0
    last_error: str = ""


class DiscoverMissesResponse(BaseModel):
    cohort: str
    state: str = ""
    total: int = 0
    status_counts: Dict[str, int] = Field(default_factory=dict)
    status_labels: Dict[str, str] = Field(default_factory=dict)
    entity_counts: Dict[str, int] = Field(default_factory=dict)
    rows: List[DiscoverMissRow] = Field(default_factory=list)


@router.get("/discover-misses", response_model=DiscoverMissesResponse)
async def discover_misses_route(
    cohort: Optional[str] = Query(None, description="all | large_cities | priority | data_centers"),
    state: Optional[str] = Query(None, description="2-letter state code; omit for the whole cohort"),
    entity: Optional[str] = Query(None, description="counties or municipalities"),
    status: Optional[str] = Query(
        None, description="never_searched, candidates_unaccepted, site_error or searched_no_match"
    ),
    q: Optional[str] = Query(None, max_length=200, description="Text search over name, id, geoid and website"),
    sort: str = Query("last_checked_at", description="state_code, name, entity, status, last_checked_at, candidate_count or checks_count"),
    dir: str = Query("asc", pattern="^(asc|desc)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> DiscoverMissesResponse:
    """Jurisdictions still missing a YouTube channel: the rows behind the Discover failed badge (#1592).

    With no ``entity``, ``status`` or ``q``, ``total`` equals that badge for the same cohort and state.
    """
    from api.batch_jobs.discover_misses import discover_misses

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection

        with get_db_connection() as conn:
            return discover_misses(
                conn, cohort=cohort, state=state, entity=entity, status=status, q=q,
                sort=sort, direction=dir, limit=limit, offset=offset,
            )

    try:
        payload = await asyncio.to_thread(_run)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("discover misses failed")
        raise HTTPException(status_code=500, detail=f"Discover misses failed: {exc}") from exc
    return DiscoverMissesResponse(**payload)


class RetryFailuresRequest(BaseModel):
    stage: str = "transcripts"
    cohort: Optional[str] = None
    state: Optional[str] = None
    group: Optional[str] = None
    reason_id: Optional[str] = Field(None, pattern=r"^[0-9a-f]{32}$")
    dry_run: bool = False


class RetryFailuresResponse(BaseModel):
    stage: str
    group: str = ""
    reason_id: str = ""
    dry_run: bool = False
    matched: int = 0
    made_due: int = 0
    already_due: int = 0


@router.post(
    "/failures/retry",
    response_model=RetryFailuresResponse,
    dependencies=[Depends(require_admin)],
)
async def retry_failures_route(req: RetryFailuresRequest) -> RetryFailuresResponse:
    """Make the failed videos of one retryable group or reason due for the next caption fetch (#802).

    Deletes nothing. The next Backfill (Transcripts row) fetches them. ``dry_run`` only counts.
    """
    st = _failure_stage(req.stage, retry=True)
    from api.batch_jobs.failure_reasons import retry_failures

    def _run() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import get_db_connection

        with get_db_connection() as conn:
            return retry_failures(
                conn,
                stage=st,
                cohort=req.cohort,
                state=req.state,
                group=req.group,
                reason_id=req.reason_id,
                dry_run=req.dry_run,
            )

    try:
        payload = await asyncio.to_thread(_run)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("retry failures failed")
        raise HTTPException(status_code=500, detail=f"Retry failed: {exc}") from exc
    return RetryFailuresResponse(**payload)


@router.get("/{batch_id}/jurisdictions", response_model=BatchJurisdictionsResponse)
async def list_batch_jurisdictions(
    batch_id: str,
    state: str = Query(..., min_length=2, max_length=2, description="USPS state code"),
) -> BatchJurisdictionsResponse:
    """Slim jurisdiction rows for one state (loaded on demand; no per-video arrays)."""
    from api.batch_jobs.batch_job_dashboard import (
        build_batch_state_jurisdictions,
    )

    st = state.strip().upper()
    try:
        rows = await asyncio.to_thread(
            build_batch_state_jurisdictions,
            batch_id=batch_id,
            state_code=st,
        )
    except Exception as exc:
        logger.exception("batch jurisdictions failed for %s %s", batch_id, st)
        raise HTTPException(
            status_code=500,
            detail=f"Batch jurisdictions failed: {exc}",
        ) from exc
    if not rows:
        from api.batch_jobs.batch_job_db import load_batch_job_from_db

        if await asyncio.to_thread(load_batch_job_from_db, batch_id) is None:
            raise HTTPException(status_code=404, detail=f"Batch not found: {batch_id}")
    payload = _sanitize_dashboard_payload({"batches": [{"jurisdictions": rows}]})
    jurs = payload.get("batches", [{}])[0].get("jurisdictions") or []
    return BatchJurisdictionsResponse(
        batch_id=batch_id,
        state_code=st,
        jurisdictions=[JurisdictionRunModel(**j) for j in jurs],
    )


@router.get("/{batch_id}", response_model=BatchJobModel)
async def get_batch_job(
    batch_id: str,
    refresh_files: bool = Query(False),
    enrich_bronze: bool = Query(False),
    include_videos: str = Query(
        "all",
        description="all | failed_only | none — per-video rows for drill-down",
    ),
) -> BatchJobModel:
    def _build_job() -> Dict[str, Any]:
        from api.batch_jobs.batch_job_db import (
            enrich_jobs_from_bronze,
            load_batch_job_from_db,
        )
        from api.batch_jobs.batch_job_status import (
            BatchJobStore,
            _recompute_summary,
            apply_batch_lifecycle,
            count_policy_files_for_jurisdiction,
            expand_batch_job_plan,
        )
        from api.batch_jobs.batch_job_dashboard import _POLICY_CACHE

        job = load_batch_job_from_db(batch_id)
        if job is None:
            try:
                job = BatchJobStore(batch_id).load()
            except FileNotFoundError as exc:
                raise HTTPException(
                    status_code=404, detail=f"Batch not found: {batch_id}"
                ) from exc

        apply_batch_lifecycle(job)
        _recompute_summary(job)
        if enrich_bronze:
            enrich_jobs_from_bronze([job])
            expand_batch_job_plan(job)
            _recompute_summary(job)
        elif refresh_files:
            for j in job.jurisdictions:
                j.file_counts = count_policy_files_for_jurisdiction(
                    _POLICY_CACHE,
                    state_code=j.state_code,
                    jurisdiction_id=j.jurisdiction_id,
                )
        d = job.to_dict()
        if include_videos in ("none", "failed_only", "running"):
            from api.batch_jobs.batch_job_dashboard import slim_batch_dict

            mode = include_videos if include_videos != "running" else "running"
            d = slim_batch_dict(d, video_mode=mode)  # type: ignore[arg-type]
        elif include_videos != "all":
            raise HTTPException(
                status_code=400,
                detail="include_videos must be all, failed_only, none, or running",
            )
        return d

    try:
        d = await asyncio.to_thread(_build_job)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("batch job detail failed for %s", batch_id)
        raise HTTPException(
            status_code=500, detail=f"Batch job load failed: {exc}"
        ) from exc
    return BatchJobModel(**d)
