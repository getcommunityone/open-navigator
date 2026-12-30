"""
Postgres persistence for YouTube pipeline batch jobs (real-time dashboard).

Table: ``bronze.youtube_batch_job_runs`` (migration 073).
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import date, datetime, timezone, tzinfo
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from psycopg2.extras import Json, RealDictCursor

from api.batch_jobs.batch_job_status import BatchJob, BatchJobStore, list_batches
from api.batch_jobs.discover_places import governments_sql
from api.batch_jobs.held_places import held_places_sql, recent_only_cohort

logger = logging.getLogger(__name__)

_ENSURED = False


def _use_db() -> bool:
    return os.getenv("BATCH_JOBS_USE_DB", "1").strip().lower() not in (
        "0",
        "false",
        "no",
        "off",
    )


def get_db_connection():
    import psycopg2

    from core_lib.db import resolve_target_database_url

    url = resolve_target_database_url()
    for bad in ("&channel_binding=require", "channel_binding=require&", "channel_binding=require"):
        url = url.replace(bad, "")
    url = url.replace("&&", "&").rstrip("?&")
    return psycopg2.connect(
        url,
        connect_timeout=int(os.getenv("PGCONNECT_TIMEOUT", "10")),
        options=os.getenv("PGOPTIONS", "-c statement_timeout=60000"),
    )


def ensure_batch_job_tables(conn: Any) -> None:
    global _ENSURED
    if _ENSURED:
        return
    cur = conn.cursor()
    try:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS bronze.youtube_batch_job_runs (
                batch_id    VARCHAR(128) PRIMARY KEY,
                step        VARCHAR(32)  NOT NULL,
                status      VARCHAR(32)  NOT NULL,
                started_at  TIMESTAMPTZ,
                updated_at  TIMESTAMPTZ  NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMPTZ,
                config      JSONB        NOT NULL DEFAULT '{}',
                summary     JSONB        NOT NULL DEFAULT '{}',
                payload     JSONB        NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_youtube_batch_job_runs_updated
                ON bronze.youtube_batch_job_runs (updated_at DESC)
            """
        )
        cur.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_youtube_batch_job_runs_running
                ON bronze.youtube_batch_job_runs (status)
                WHERE status = 'running'
            """
        )
    finally:
        cur.close()
    conn.commit()
    try:
        from core_lib.batch_job_run import ensure_tables, safe_error

        ensure_tables(conn)
        conn.commit()
    except Exception as exc:
        # Said once, not on every list call: without the run tables the list still reads youtube_batch_job_runs.
        conn.rollback()
        logger.warning("batch_job_run tables not ready: %s", safe_error(exc))
    _ENSURED = True


def upsert_batch_job(conn: Any, job: BatchJob) -> None:
    ensure_batch_job_tables(conn)
    payload = job.to_dict()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO bronze.youtube_batch_job_runs (
                batch_id, step, status, started_at, updated_at, finished_at,
                config, summary, payload
            ) VALUES (
                %(batch_id)s, %(step)s, %(status)s,
                %(started_at)s::timestamptz, %(updated_at)s::timestamptz,
                NULLIF(%(finished_at)s, '')::timestamptz,
                %(config)s, %(summary)s, %(payload)s
            )
            ON CONFLICT (batch_id) DO UPDATE SET
                step = EXCLUDED.step,
                status = EXCLUDED.status,
                started_at = EXCLUDED.started_at,
                updated_at = EXCLUDED.updated_at,
                finished_at = EXCLUDED.finished_at,
                config = EXCLUDED.config,
                summary = EXCLUDED.summary,
                payload = EXCLUDED.payload
            """,
            {
                "batch_id": job.batch_id,
                "step": job.step,
                "status": job.status,
                "started_at": job.started_at or None,
                "updated_at": job.updated_at,
                "finished_at": job.finished_at or "",
                "config": Json(job.config or {}),
                "summary": Json(job.summary or {}),
                "payload": Json(payload),
            },
        )
        try:
            from core_lib.batch_job_run import record_youtube, safe_error

            cur.execute("SAVEPOINT batch_job_run")
            try:
                record_youtube(
                    conn,
                    batch_id=job.batch_id,
                    step=job.step,
                    status=job.status,
                    started_at=job.started_at,
                    finished_at=job.finished_at,
                    updated_at=job.updated_at,
                    config=job.config or {},
                    summary=job.summary or {},
                    payload=payload,
                )
                cur.execute("RELEASE SAVEPOINT batch_job_run")
            except Exception as exc:
                cur.execute("ROLLBACK TO SAVEPOINT batch_job_run")
                logger.warning(
                    "batch_job_run youtube copy skipped for %s: %s",
                    job.batch_id,
                    safe_error(exc),
                )
        except Exception as exc:
            from core_lib.batch_job_run import safe_error

            logger.warning(
                "batch_job_run youtube copy skipped for %s: %s",
                job.batch_id,
                safe_error(exc),
            )
    finally:
        cur.close()
    conn.commit()


def sync_batch_job_to_db(job: BatchJob) -> None:
    if not _use_db():
        return
    try:
        with get_db_connection() as conn:
            upsert_batch_job(conn, job)
    except Exception as exc:
        logger.warning("batch job DB sync failed for %s: %s", job.batch_id, exc)


def _job_from_db_row(row: Dict[str, Any]) -> BatchJob:
    """Build a batch from its stored payload, preferring the parent duration.

    ``duration_seconds`` is ``batch_job_run.duration_seconds``. When that column
    is null (the run has not finished, or the parent row is missing), the
    elapsed time already measured into ``summary`` is left as it is.
    """
    payload = row["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    job = BatchJob.from_dict(payload)
    stored = row.get("duration_seconds")
    if stored is None:
        return job
    from core_lib.batch_job_run import screen_elapsed

    summary = dict(job.summary or {})
    summary["elapsed_seconds"] = screen_elapsed(float(stored), None)
    job.summary = summary
    return job


def list_batch_jobs_from_db(*, limit: int = 100) -> List[BatchJob]:
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            try:
                cur.execute(
                    """
                    SELECT y.payload, r.duration_seconds
                    FROM bronze.youtube_batch_job_runs y
                    LEFT JOIN bronze.batch_job_run_youtube u ON u.batch_id = y.batch_id
                    LEFT JOIN bronze.batch_job_run r ON r.id = u.batch_job_run_id
                    ORDER BY y.updated_at DESC NULLS LAST
                    LIMIT %s
                    """,
                    (limit,),
                )
            except Exception:
                conn.rollback()
                cur.execute(
                    """
                    SELECT payload, NULL::double precision AS duration_seconds
                    FROM bronze.youtube_batch_job_runs
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT %s
                    """,
                    (limit,),
                )
            rows = cur.fetchall()
    return [_job_from_db_row(row) for row in rows]


def reap_stale_running_batches(*, limit: int = 30) -> int:
    """Cancel ``running`` batch rows whose recorded activity has gone stale.

    The dashboard counts ``status = 'running'`` rows, but a row stays ``running``
    after its worker dies or starts skipping already-done work — the per-job
    stale-cancel (``apply_batch_lifecycle`` → ``_maybe_stale_cancel_batch``,
    BATCH_JOB_INACTIVITY_SECONDS, default 3600s) only fires when a job is
    otherwise touched, which never happens for an abandoned run. Sweeping it here,
    on the dashboard read path, keeps ``totals.running`` honest instead of pinning
    it at a phantom count. Returns the number of rows whose status changed.
    """
    if not _use_db():
        return 0
    # Lazy import: batch_job_status imports this module, so import its lifecycle
    # helpers at call time to avoid a circular import at module load.
    from api.batch_jobs.batch_job_status import apply_batch_lifecycle, persist_batch_job

    reaped = 0
    try:
        with get_db_connection() as conn:
            ensure_batch_job_tables(conn)
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT payload
                    FROM bronze.youtube_batch_job_runs
                    WHERE status = 'running'
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
        for row in rows:
            payload = row["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            job = BatchJob.from_dict(payload)
            if apply_batch_lifecycle(job):
                persist_batch_job(job)  # writes cancelled/completed status back
                reaped += 1
    except Exception as exc:
        logger.warning("stale batch reap failed: %s", exc)
    return reaped


def cancel_running_batches(
    *,
    reason: str = "operator Stop all",
    step: str | None = None,
    limit: int = 50,
) -> int:
    """Force-cancel ``running`` batch rows (used by dashboard Stop all).

    Stop kills launch PIDs tracked in ``launch.json``, but orphan / already-dead
    workers leave ``youtube_batch_job_runs.status = 'running'``, which keeps
    ``totals.running > 0`` and disables **Run all** (#742). Returns how many
    rows were cancelled.
    """
    if not _use_db():
        return 0
    from api.batch_jobs.batch_job_status import persist_batch_job

    cancelled = 0
    step_l = (step or "").strip().lower() or None
    try:
        with get_db_connection() as conn:
            ensure_batch_job_tables(conn)
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT payload
                    FROM bronze.youtube_batch_job_runs
                    WHERE status = 'running'
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT %s
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
        finished = datetime.now(timezone.utc).isoformat()
        for row in rows:
            payload = row["payload"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            job = BatchJob.from_dict(payload)
            if (job.status or "").lower() != "running":
                continue
            if step_l and (job.step or "").lower() != step_l:
                continue
            job.status = "cancelled"
            job.finished_at = finished
            cfg = dict(job.config or {})
            cfg["stop_all_reason"] = reason
            job.config = cfg
            for j in job.jurisdictions:
                if (j.status or "").lower() == "running":
                    j.status = "failed"
                    j.exit_code = -1
                    j.finished_at = finished
                    j.updated_at = finished
                    j.current_video_id = ""
                    j.current_video_title = ""
                    j.current_video_started_at = ""
            persist_batch_job(job)
            cancelled += 1
    except Exception as exc:
        logger.warning("cancel running batches failed: %s", exc)
    return cancelled


def policy_event_counts_24h(conn: Any) -> Dict[str, Any]:
    """
    Pipeline counts from the per-event bronze stamps (migration 083):

    - ``analysis`` / ``reports`` / ``*_errors`` — events in the last 24h.
    - ``*_total`` — all-time count of transcripts/analyses/reports (one live,
      de-duplicated source for the "on disk" cards and progress %, instead of
      summing per-batch disk scans, which double-counts transcripts across
      overlapping batches and goes stale for analysis/reports).
    - ``last_*_at`` — most recent stamp per step; drives the "ago" cards and,
      unlike the batch ``updated_at`` clock, reflects standalone analyze runs.

    Returns zeros/empty strings if the columns do not exist yet (migration not
    applied), so the dashboard falls back to the batch-summary counters.
    """
    out: Dict[str, Any] = {
        "analysis": 0,
        "reports": 0,
        "analysis_errors": 0,
        "reports_errors": 0,
        "transcripts_total": 0,
        "analysis_total": 0,
        "reports_total": 0,
        "last_transcript_at": "",
        "last_analysis_at": "",
        "last_report_at": "",
    }
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) FILTER (
                        WHERE policy_analysis_at >= now() - interval '24 hours'
                    )::int AS analysis,
                    COUNT(*) FILTER (
                        WHERE policy_report_at >= now() - interval '24 hours'
                    )::int AS reports,
                    COUNT(*) FILTER (
                        WHERE policy_analysis_error IS NOT NULL
                          AND last_updated >= now() - interval '24 hours'
                    )::int AS analysis_errors,
                    COUNT(*) FILTER (
                        WHERE policy_report_error IS NOT NULL
                          AND last_updated >= now() - interval '24 hours'
                    )::int AS reports_errors,
                    COUNT(*) FILTER (WHERE transcript_download_at IS NOT NULL)::int
                        AS transcripts_total,
                    COUNT(*) FILTER (WHERE policy_analysis_at IS NOT NULL)::int
                        AS analysis_total,
                    COUNT(*) FILTER (WHERE policy_report_at IS NOT NULL)::int
                        AS reports_total,
                    MAX(transcript_download_at) AS last_transcript_at,
                    MAX(policy_analysis_at) AS last_analysis_at,
                    MAX(policy_report_at) AS last_report_at
                FROM bronze.bronze_event_youtube
                """
            )
            row = cur.fetchone()
        if row:
            out["analysis"] = int(row[0] or 0)
            out["reports"] = int(row[1] or 0)
            out["analysis_errors"] = int(row[2] or 0)
            out["reports_errors"] = int(row[3] or 0)
            out["transcripts_total"] = int(row[4] or 0)
            out["analysis_total"] = int(row[5] or 0)
            out["reports_total"] = int(row[6] or 0)
            tz = _session_tz(conn)
            out["last_transcript_at"] = _iso_ts(row[7], tz)
            out["last_analysis_at"] = _iso_ts(row[8], tz)
            out["last_report_at"] = _iso_ts(row[9], tz)
    except Exception as exc:
        # Columns missing (pre-083) or transient DB error — degrade to zeros so the
        # dashboard falls back to the disk-scan counters.
        conn.rollback()
        logger.debug("policy_event_counts_24h unavailable: %s", exc)
    return out


# Pipeline stages, in funnel order. Each (scope, stage) pair is one report row,
# so adding a metric is a field and adding a dimension (state, later jurisdiction)
# is more rows — not more columns.
# Seven funnel stages (#755). Light stamps use policy_analysis_* / policy_report_*;
# full stamps use policy_*_full_*. Legacy ``analyses``/``reports`` aliases map to light.
PIPELINE_STAGES = (
    "discover",
    "videos",
    "transcripts",
    "transcripts_diarized",  # #3493: speaker-labelled transcripts (Gemini audio pass)
    "analyses_light",
    "reports_light",
    "analyses_full",
    "reports_full",
)


def _stage_report_filters(
    cohort: str | None, conn: Any
) -> tuple[Optional[List[str]], Optional[List[str]]]:
    """Return ``(jurisdiction_ids, state_codes)`` filters for a launch cohort.

    - ``data_centers``: jurisdiction_id ∈ DC site-belt ∪ meeting-mention set
    - ``large_cities``: governing cities of 100,000+ people (#5051)
    - ``priority``: state_code ∈ priority launch states
    - ``all`` / unset: no filter (full warehouse)
    """
    cohort_norm = (cohort or "").strip().lower() or None
    if cohort_norm in ("data_centers", "large_cities"):
        from api.batch_jobs.cohorts import cohort_jurisdiction_ids

        ids = cohort_jurisdiction_ids(cohort_norm, conn)
        return (list(ids) if ids else [], None)
    if cohort_norm == "priority":
        from api.batch_jobs.cohorts import PRIORITY_STATE_CODES

        return (None, list(PRIORITY_STATE_CODES))
    return (None, None)


def _stage_report_jid_filter(cohort: str | None, conn: Any) -> Optional[List[str]]:
    """Deprecated wrapper — prefer ``_stage_report_filters``."""
    jids, _states = _stage_report_filters(cohort, conn)
    return jids


def _stage_timing(
    conn: Any,
    jid_filter: Optional[List[str]] = None,
    state_filter: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Per-stage cadence: median seconds between recent completions (~throughput
    per file) and the most recent output file path. Column names are fixed (not
    user input), so the f-string is safe. Empty on pre-083 DBs.

    ``jid_filter`` / ``state_filter`` are the cohort's filters from
    ``_stage_report_filters`` (#678): with a cohort the cadence, last file and
    ETA are read over the cohort's videos only, the same rows the stage funnel
    counts, so a Data centers view never shows the national pace. Transcripts
    match through their ``bronze_event_youtube`` row. ``None`` is unfiltered.

    ``avg_seconds`` is the median gap between *completed* rows, so it freezes
    during a stall — no new row means no new gap, and gaps >= 1h are filtered
    out anyway. To keep ``/hr`` and ETA honest, we also return:

    - ``stale_seconds``: the open trailing gap (``now() - last_at``), i.e. how
      long we have already been waiting for the next completion.
    - ``effective_seconds``: ``max(avg_seconds, stale_seconds)`` — once the next
      file is overdue, the best estimate of the current per-file pace is at
      least how long we have waited. It degrades while stalled and snaps back to
      ``avg_seconds`` the moment a file lands. Consumers showing a live rate for
      an idle (not-running) stage should ignore ``stale_seconds``.
    """

    def _one(
        ts_col: str, path_col: str, table: str = "bronze.bronze_event_youtube"
    ) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "avg_seconds": None,
            "last_path": "",
            "last_at": "",
            "stale_seconds": None,
            "effective_seconds": None,
        }
        scope_sql = ""
        params: tuple = ()
        if jid_filter is not None or state_filter is not None:
            params = (jid_filter, jid_filter, state_filter, state_filter)
            if table == "bronze.bronze_event_youtube":
                scope_sql = (
                    " AND (%s::text[] IS NULL OR t.jurisdiction_id = ANY(%s))"
                    " AND (%s::text[] IS NULL OR t.state_code = ANY(%s))"
                )
            else:
                yt_where = (
                    "(%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))"
                    " AND (%s::text[] IS NULL OR y.state_code = ANY(%s))"
                )
                scope_sql = f" AND t.video_id IN (SELECT y.video_id FROM bronze.bronze_event_youtube y WHERE {yt_where})"
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    WITH recent AS (
                        SELECT {ts_col} AS ts, {path_col} AS path
                        FROM {table} t
                        WHERE {ts_col} IS NOT NULL{scope_sql}
                        ORDER BY {ts_col} DESC LIMIT 150
                    ),
                    gaps AS (
                        SELECT EXTRACT(EPOCH FROM (ts - LAG(ts) OVER (ORDER BY ts))) AS gap
                        FROM recent
                    ),
                    latest AS (
                        SELECT ts, path FROM recent ORDER BY ts DESC LIMIT 1
                    )
                    SELECT
                        (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY gap)
                           FROM gaps WHERE gap > 0 AND gap < 3600) AS med_gap,
                        (SELECT path FROM latest) AS last_path,
                        (SELECT ts FROM latest) AS last_at,
                        EXTRACT(EPOCH FROM (now() - (SELECT ts FROM latest))) AS stale_seconds
                    """,
                    params or None,
                )
                row = cur.fetchone()
            if row:
                out["avg_seconds"] = round(float(row[0]), 1) if row[0] is not None else None
                out["last_path"] = str(row[1] or "")
                out["last_at"] = _iso_ts(row[2], _session_tz(conn))
                out["stale_seconds"] = (
                    round(float(row[3]), 1) if row[3] is not None else None
                )
                avg = out["avg_seconds"]
                stale = out["stale_seconds"]
                if avg is not None:
                    out["effective_seconds"] = (
                        round(max(avg, stale), 1) if stale is not None else avg
                    )
        except Exception:
            conn.rollback()
        return out

    def _one_diarized() -> Dict[str, Any]:
        """Per-meeting cadence for Stage 4 (``transcripts_diarized``) from ``bronze.bronze_meeting_pass2_turn`` (#5447).

        Each meeting writes many turn rows at once, so aggregate ``MAX(loaded_at)`` per ``video_id`` before measuring
        inter-meeting gaps; scope through ``public.meeting_reading`` to match ``_diarized_by_state``.
        """
        out: Dict[str, Any] = {
            "avg_seconds": None,
            "last_path": "",
            "last_at": "",
            "stale_seconds": None,
            "effective_seconds": None,
        }
        join_sql = ""
        where_sql = ""
        params: tuple = ()
        if jid_filter is not None or state_filter is not None:
            params = (jid_filter, jid_filter, state_filter, state_filter)
            join_sql = (
                " LEFT JOIN ("
                "   SELECT DISTINCT ON (video_id) video_id, state_code, jurisdiction_id"
                "   FROM public.meeting_reading ORDER BY video_id"
                " ) p ON p.video_id = m.video_id"
            )
            where_sql = (
                " WHERE (%s::text[] IS NULL OR p.jurisdiction_id = ANY(%s))"
                "   AND (%s::text[] IS NULL OR p.state_code = ANY(%s))"
            )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    WITH per_meeting AS (
                        SELECT video_id, MAX(loaded_at) AS ts
                        FROM bronze.bronze_meeting_pass2_turn
                        WHERE loaded_at IS NOT NULL
                        GROUP BY video_id
                    ),
                    recent AS (
                        SELECT m.ts AS ts, m.video_id AS path
                        FROM per_meeting m{join_sql}{where_sql}
                        ORDER BY m.ts DESC LIMIT 150
                    ),
                    gaps AS (
                        SELECT EXTRACT(EPOCH FROM (ts - LAG(ts) OVER (ORDER BY ts))) AS gap
                        FROM recent
                    ),
                    latest AS (
                        SELECT ts, path FROM recent ORDER BY ts DESC LIMIT 1
                    )
                    SELECT
                        (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY gap)
                           FROM gaps WHERE gap > 0 AND gap < 3600) AS med_gap,
                        (SELECT path FROM latest) AS last_path,
                        (SELECT ts FROM latest) AS last_at,
                        EXTRACT(EPOCH FROM (now() - (SELECT ts FROM latest))) AS stale_seconds
                    """,
                    params or None,
                )
                row = cur.fetchone()
            if row:
                out["avg_seconds"] = round(float(row[0]), 1) if row[0] is not None else None
                out["last_path"] = str(row[1] or "")
                out["last_at"] = _iso_ts(row[2], _session_tz(conn))
                out["stale_seconds"] = (
                    round(float(row[3]), 1) if row[3] is not None else None
                )
                avg = out["avg_seconds"]
                stale = out["stale_seconds"]
                if avg is not None:
                    out["effective_seconds"] = (
                        round(max(avg, stale), 1) if stale is not None else avg
                    )
        except Exception:
            conn.rollback()
        return out

    # Videos ▶ Run is catalog: upserts bump ``last_updated`` with --skip-transcripts.
    # Timing must follow that clock (and caption stamps when present), not only
    # ``transcript_download_at``, or Last activity freezes during catalog (#757).
    vids = _one(
        "CASE"
        " WHEN last_updated IS NULL THEN transcript_download_at"
        " WHEN transcript_download_at IS NULL THEN last_updated"
        " ELSE GREATEST(last_updated, transcript_download_at)"
        " END",
        "COALESCE(NULLIF(transcript_file_path, ''), NULLIF(title, ''), video_id)",
    )
    # Transcripts cadence/last-file come from bronze_event_youtube_transcript (where the
    # backfill actually writes), not the YouTube download stamp — otherwise the
    # dashboard reads "stalled · 0/hr · last file <days ago>" while a DB-only
    # backfill is inserting fine. video_id stands in for the missing file path.
    transcripts = _one(
        "COALESCE(last_updated, created_at)",
        "video_id",
        table="bronze.bronze_event_youtube_transcript",
    )
    diarized = _one_diarized()
    light_a = _one("policy_analysis_at", "policy_analysis_path")
    light_r = _one("policy_report_at", "policy_report_path")
    full_a = _one("policy_analysis_full_at", "policy_analysis_full_path")
    full_r = _one("policy_report_full_at", "policy_report_full_path")
    return {
        "videos": vids,
        "transcripts": transcripts,
        "transcripts_diarized": diarized,
        "analyses_light": light_a,
        "reports_light": light_r,
        "analyses_full": full_a,
        "reports_full": full_r,
        # Back-compat keys for older UI clients.
        "analyses": light_a,
        "reports": light_r,
    }


def discover_last_at_sql(conn: Any) -> str:
    """Per-row SQL for Discover's Last activity on the scraped-jurisdiction tables (#770, #4593).

    The latest of ``discovered_at`` (a channel found), ``channel_checked_at`` (the site check and the YouTube search
    both done) and ``site_checked_at`` (the website check done). A run whose YouTube searches are used up for the
    day still checks each place's website, but stamps only ``site_checked_at``; leaving it out stopped the clock for
    the rest of the day (#4593). Each stamp is read only when both core tables have it. Read-only: the columns are
    added by the writers, never here.
    """
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT column_name, COUNT(*)
                FROM information_schema.columns
                WHERE table_schema = 'bronze'
                  AND table_name IN ('bronze_jurisdictions_counties_scraped',
                                     'bronze_jurisdictions_municipalities_scraped')
                  AND column_name IN ('channel_checked_at', 'site_checked_at')
                GROUP BY column_name
                """
            )
            rows = cur.fetchall()
        on_both = {str(r[0]) for r in rows or [] if r and int(r[1]) == 2}
        return _discover_activity_expr(on_both)
    except Exception as exc:
        conn.rollback()
        logger.debug("discover_last_at_sql: column lookup failed: %s", exc)
    return "discovered_at"


def _discover_activity_expr(stamp_cols: set[str]) -> str:
    """``GREATEST`` over ``discovered_at`` and whichever Discover stamps a table has (#4593); NULLs are skipped."""
    cols = ["discovered_at"] + [c for c in ("channel_checked_at", "site_checked_at") if c in stamp_cols]
    return cols[0] if len(cols) == 1 else f"GREATEST({', '.join(cols)})"


# The YouTube API quota day starts at midnight Pacific (#4228, #4593).
_MIDNIGHT_PACIFIC_SQL = (
    "(date_trunc('day', now() AT TIME ZONE 'America/Los_Angeles') AT TIME ZONE 'America/Los_Angeles')"
)


_PIPELINE_REPORT_ATTEMPTED_PREDICATE = (
    "(y.transcript_download_at IS NOT NULL OR y.transcript_file_error IS NOT NULL)"
)


def pipeline_report_states(
    conn: Any,
    cohort: str | None = None,
    *,
    _filters: tuple[list[str] | None, list[str] | None] | None = None,
) -> list[str]:
    """Sorted 2-letter state codes surfaced by ``pipeline_stage_report`` for ``cohort`` (#1658).

    Uses the same attempted-YouTube predicate as ``pipeline_stage_report`` without
    running the full multi-stage aggregates, scraped-table counts, transcript join,
    or timing percentiles.
    """
    jid_filter, state_filter = (
        _filters if _filters is not None else _stage_report_filters(cohort, conn)
    )
    if jid_filter is not None and not jid_filter:
        return []
    if state_filter is not None and not state_filter:
        return []
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT DISTINCT y.state_code
                FROM bronze.bronze_event_youtube y
                WHERE NULLIF(y.state_code, '') IS NOT NULL
                  AND y.state_code <> '??'
                  AND {_PIPELINE_REPORT_ATTEMPTED_PREDICATE}
                  AND (%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR y.state_code = ANY(%s))
                ORDER BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            return [str(r[0]) for r in cur.fetchall() if r and r[0]]
    except Exception as exc:
        conn.rollback()
        logger.debug("pipeline_report_states unavailable: %s", exc)
        return []


HELD_SOURCES = ("youtube", "localview", "openpublica", "internet_archive")
"""Where a held transcript came from (#3005): captions we fetched, LocalView's, Open Publica's, archive.org's (#5706)."""

SPEAKER_SOURCES: dict[str, dict[str, str]] = {
    "gemini": {
        "label": "Gemini audio pass", "schedule": "nightly", "out_of": "transcripts",
        "table": "bronze.bronze_meeting_pass2_turn",
        "sql": """SELECT 'gemini'::text AS source, video_id AS id, MAX(loaded_at) AS at, true AS found
                    FROM bronze.bronze_meeting_pass2_turn GROUP BY video_id""",
    },
    "openpublica_labels": {
        "label": "Open Publica, voices told apart", "schedule": "nightly", "out_of": "asked",
        "table": "bronze.bronze_openpublica_transcript",
        "sql": """SELECT 'openpublica_labels', 'openpublica:' || meeting_id, fetched_at, COALESCE(segment_count, 0) > 0
                    FROM bronze.bronze_openpublica_transcript WHERE status = 'ok'""",
    },
    "openpublica_names": {
        "label": "Open Publica, names added by our rules", "schedule": "nightly", "out_of": "openpublica_labels",
        "table": "bronze.bronze_openpublica_speaker_name",
        "sql": """SELECT 'openpublica_names', 'openpublica:' || meeting_id, MAX(extracted_at), true
                    FROM bronze.bronze_openpublica_speaker_name GROUP BY meeting_id""",
    },
    "vidnavigator": {
        "label": "VidNavigator, who spoke", "schedule": "one_run", "out_of": "asked",
        "table": "bronze.bronze_vidnavigator_speaker_read",
        "sql": """SELECT 'vidnavigator', video_id, completed_at, speaker_count > 0
                    FROM bronze.bronze_vidnavigator_speaker_read""",
    },
}
"""Where the speaker labels come from (#5706), in the order the page lists them. ``out_of`` is the total a line is
shown against: the YouTube and LocalView ``transcripts`` held, the meetings the source was ``asked`` about, or another
source's line. ``schedule`` is ``nightly`` or ``one_run``: a source that ran once is never late."""

_VIDEO_STATE_SQL = """
    LEFT JOIN bronze.bronze_event_youtube y ON y.video_id = v.video_id
    LEFT JOIN bronze.bronze_events_localview lv ON lv.datasource_id = v.video_id AND y.video_id IS NULL
"""
"""A video's state (#3005): bronze_event_youtube, else LocalView (datasource_id is the YouTube id)."""

_VIDEO_SCOPE_SQL = """
    COALESCE(NULLIF(y.state_code, ''), NULLIF(lv.state_code, ''), '??') AS st
"""

_VIDEO_FILTER_SQL = """
    WHERE (%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))
      AND (%s::text[] IS NULL OR COALESCE(NULLIF(y.state_code, ''), NULLIF(lv.state_code, '')) = ANY(%s))
"""
"""A jurisdiction Filter matches only bronze_event_youtube rows: LocalView carries no jurisdiction_id (#683)."""


_SLOW_COUNTS_TTL_S = 120.0
_HOLD_S = {"_diarized_by_state": 600.0}
"""Counts held longer than ``_SLOW_COUNTS_TTL_S``: the speaker sources take about 5 s and move once a night (#5706)."""
_slow_counts_cache: dict[tuple, tuple] = {}


def _cached_counts(fn: Any) -> Any:
    """Hold a slow whole-table count for two minutes (#3005): the page polls every few seconds while a run is live,
    and these totals (hundreds of thousands of transcripts and readings) move slowly. An empty result isn't held."""

    def wrapper(conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None) -> Any:
        key = (fn.__name__, tuple(sorted(jid_filter)) if jid_filter is not None else None,
               tuple(sorted(state_filter)) if state_filter is not None else None)
        hit = _slow_counts_cache.get(key)
        now = time.monotonic()
        if hit and now - hit[0] < _HOLD_S.get(fn.__name__, _SLOW_COUNTS_TTL_S):
            return hit[1]
        value = fn(conn, jid_filter, state_filter)
        if value:
            _slow_counts_cache[key] = (now, value)
        return value

    wrapper.__name__ = fn.__name__
    wrapper.__wrapped__ = fn  # type: ignore[attr-defined]
    return wrapper


_SESSION_TZ: Dict[str, tzinfo] = {}


def _session_tz(conn: Any) -> Optional[tzinfo]:
    """The database session's ``TimeZone``: a ``timestamp without time zone`` column
    written with ``now()`` holds wall time in it (America/Chicago on the warehouse),
    not this machine's zone (#3343). Cached once found; ``None`` when it can't be read."""
    if "tz" in _SESSION_TZ:
        return _SESSION_TZ["tz"]
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW TimeZone")
            row = cur.fetchone()
        name = row[0] if isinstance(row, (tuple, list)) else next(iter(dict(row).values()))
        tz = ZoneInfo(str(name))
    except Exception:  # noqa: BLE001 - fake conns in tests, unknown zone names
        try:
            conn.rollback()
        except Exception:  # noqa: BLE001
            pass
        return None
    _SESSION_TZ["tz"] = tz
    return tz


def _iso_ts(v: Any, tz: Optional[tzinfo] = None) -> str:
    """UTC ISO text (``...+00:00``) for a stamp the dashboard shows (#3343).

    A naive value is wall time in the database session's zone ``tz``; without
    ``tz`` it is read as this machine's local time. Every stamp leaves in UTC, so
    they compare correctly as text and the browser reads them in its own zone."""
    if v is None or v == "":
        return ""
    if isinstance(v, datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=tz) if tz is not None else v.astimezone()
        return v.astimezone(timezone.utc).isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return str(v)


@_cached_counts
def _held_transcripts_by_state(
    conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None
) -> dict[str, dict[str, Any]]:
    """Transcripts held per state, by source (#3005). Empty on a database without these tables."""
    out: dict[str, dict[str, Any]] = {}

    def rec(st: str) -> dict[str, Any]:
        return out.setdefault(st, {**{k: 0 for k in HELD_SOURCES}, "last_at": ""})

    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                -- held_transcripts (#3005)
                SELECT {_VIDEO_SCOPE_SQL},
                    COUNT(*) FILTER (WHERE v.transcript_source = 'localview')::int AS localview,
                    COUNT(*) FILTER (WHERE COALESCE(v.transcript_source, '') <> 'localview'
                                     AND COALESCE(v.transcript_source, '') !~ '^(tombstone|excluded)')::int AS youtube,
                    MAX(COALESCE(v.last_updated, v.created_at)) AS last_at
                FROM bronze.bronze_event_youtube_transcript v
                {_VIDEO_STATE_SQL}
                {_VIDEO_FILTER_SQL}
                GROUP BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, localview, youtube, last_at in cur.fetchall():
                r = rec(str(st))
                r["localview"] += int(localview or 0)
                r["youtube"] += int(youtube or 0)
                r["last_at"] = max(r["last_at"], _iso_ts(last_at, _session_tz(conn)))
    except Exception as exc:
        conn.rollback()
        logger.debug("held transcripts unavailable: %s", exc)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                -- held_openpublica (#3005)
                SELECT COALESCE(NULLIF(x.state_code, ''), '??') AS st, COUNT(*)::int, MAX(ot.fetched_at)
                FROM bronze.bronze_openpublica_transcript ot
                JOIN bronze.bronze_openpublica_meeting m ON m.meeting_id = ot.meeting_id
                JOIN gold.openpublica_jurisdiction_crosswalk x ON x.government_id = m.government_id
                WHERE ot.status = 'ok'
                  AND NOT EXISTS (SELECT 1 FROM bronze.bronze_event_youtube_transcript t
                                  WHERE t.video_id = m.video_id)
                  AND (%s::text[] IS NULL OR x.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR x.state_code = ANY(%s))
                GROUP BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, n, last_at in cur.fetchall():
                r = rec(str(st))
                r["openpublica"] += int(n or 0)
                r["last_at"] = max(r["last_at"], _iso_ts(last_at, _session_tz(conn)))
    except Exception as exc:
        conn.rollback()
        logger.debug("Open Publica transcripts unavailable: %s", exc)
    try:
        with conn.cursor() as cur:
            # The video's YouTube id is the matched one, else the 11 characters yt-dlp ends an archive.org name with.
            cur.execute(
                """
                -- held_internet_archive (#5706)
                SELECT COALESCE(NULLIF(j.state_code, ''), '??') AS st, COUNT(*)::int, MAX(t.fetched_at)
                FROM bronze.bronze_internet_archive_transcript t
                LEFT JOIN public.meeting_internet_archive m ON m.identifier = t.identifier
                LEFT JOIN public.jurisdictions j ON j.jurisdiction_id = m.jurisdiction_id
                WHERE t.status = 'ok'
                  AND NOT EXISTS (SELECT 1 FROM bronze.bronze_event_youtube_transcript y
                                  WHERE y.video_id = COALESCE(m.youtube_video_id, right(t.identifier, 11)))
                  AND (%s::text[] IS NULL OR m.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR j.state_code = ANY(%s))
                GROUP BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, n, last_at in cur.fetchall():
                r = rec(str(st))
                r["internet_archive"] += int(n or 0)
                r["last_at"] = max(r["last_at"], _iso_ts(last_at, _session_tz(conn)))
    except Exception as exc:
        conn.rollback()
        logger.debug("archive.org transcripts unavailable: %s", exc)
    return out


@_cached_counts
def _readings_by_state(
    conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None
) -> dict[str, dict[str, Any]]:
    """Meetings with a reading per state (#3005): a Jev screen, topic lean or proposition, or a lite Part 1 stamp."""
    out: dict[str, dict[str, Any]] = {}
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                -- analysis_readings (#3005)
                WITH r AS (
                    SELECT video_id, MAX(screened_at)::timestamp AS at, true AS jev
                      FROM bronze.bronze_transcript_proposition_jev GROUP BY video_id
                    UNION ALL
                    SELECT video_id, MAX(screened_at)::timestamp, true
                      FROM bronze.bronze_transcript_topic_lean_jev GROUP BY video_id
                    UNION ALL
                    SELECT video_id, MAX(screened_at)::timestamp, true
                      FROM bronze.bronze_transcript_screen_jev GROUP BY video_id
                    UNION ALL
                    SELECT video_id, policy_analysis_at, false
                      FROM bronze.bronze_event_youtube WHERE policy_analysis_at IS NOT NULL
                ),
                v AS (SELECT video_id, MAX(at) AS at, bool_or(jev) AS jev FROM r GROUP BY video_id)
                SELECT {_VIDEO_SCOPE_SQL},
                    COUNT(*)::int AS done,
                    COUNT(*) FILTER (WHERE v.jev)::int AS jev,
                    MAX(v.at) AS last_at
                FROM v
                {_VIDEO_STATE_SQL}
                {_VIDEO_FILTER_SQL}
                GROUP BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, done, jev, last_at in cur.fetchall():
                out[str(st)] = {"done": int(done or 0), "jev": int(jev or 0), "last_at": _iso_ts(last_at, _session_tz(conn))}
    except Exception as exc:
        conn.rollback()
        logger.debug("analysis readings unavailable: %s", exc)
    return out


def _tables_present(conn: Any, names: list[str]) -> set[str]:
    """Which of these tables or views this database has, so a missing one leaves out its own line only."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                -- tables_present (#5706)
                SELECT n FROM unnest(%s::text[]) AS n WHERE to_regclass(n) IS NOT NULL
                """,
                (names,),
            )
            return {str(r[0]) for r in cur.fetchall()}
    except Exception as exc:  # noqa: BLE001 - no tables read as none held
        conn.rollback()
        logger.debug("table check unavailable: %s", exc)
        return set()


@_cached_counts
def _diarized_by_state(
    conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None
) -> dict[str, dict[str, Any]]:
    """Meetings we know the speakers of, per state (#3493, #5706): in all, each meeting once, and by source.

    The sources are ``SPEAKER_SOURCES``. One meeting can hold labels from several, under different ids, so a meeting is
    its ``public.meeting_source_map`` key; one the map doesn't hold counts under its own id. Its place is the map's,
    else its reading's, its YouTube video's or its archive.org copy's. A source whose table is missing is left out.
    Counts only: no speaker's name is read here."""
    out: dict[str, dict[str, Any]] = {}
    places = ("public.meeting_source_map", "public.meeting_reading", "bronze.bronze_event_youtube",
              "public.meeting_internet_archive")
    have = _tables_present(conn, [v["table"] for v in SPEAKER_SOURCES.values()] + list(places))
    legs = [v["sql"] for v in SPEAKER_SOURCES.values() if v["table"] in have]
    if not legs:
        return out
    none = "SELECT NULL::text AS id, NULL::text AS state_code, NULL::text AS jurisdiction_id"
    place_sql = {
        "public.meeting_source_map": "SELECT source_id AS id, state_code, jurisdiction_id, meeting_key"
                                     " FROM public.meeting_source_map",
        "public.meeting_reading": "SELECT DISTINCT ON (video_id) video_id AS id, state_code, jurisdiction_id"
                                  " FROM public.meeting_reading ORDER BY video_id",
        "bronze.bronze_event_youtube": "SELECT video_id AS id, state_code, jurisdiction_id FROM bronze.bronze_event_youtube",
        "public.meeting_internet_archive": "SELECT DISTINCT ON (a.youtube_video_id) a.youtube_video_id AS id,"
                                           " j.state_code, a.jurisdiction_id FROM public.meeting_internet_archive a"
                                           " JOIN public.jurisdictions j ON j.jurisdiction_id = a.jurisdiction_id"
                                           " WHERE a.youtube_video_id IS NOT NULL ORDER BY a.youtube_video_id, a.identifier",
    }
    m, p, y, ia = (
        place_sql[t] if t in have else none + (", NULL::text AS meeting_key" if t == places[0] else "") for t in places
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                -- transcripts_diarized (#3493, #5706)
                WITH s AS MATERIALIZED ({" UNION ALL ".join(legs)}),
                m AS ({m}), p AS ({p}), y AS ({y}), ia AS ({ia}),
                j AS MATERIALIZED (
                    SELECT s.source, s.at, s.found, COALESCE(m.meeting_key, s.id) AS meeting_key,
                           COALESCE(m.jurisdiction_id, p.jurisdiction_id, y.jurisdiction_id, ia.jurisdiction_id) AS jid,
                           COALESCE(NULLIF(m.state_code, ''), NULLIF(p.state_code, ''), NULLIF(y.state_code, ''),
                                    NULLIF(ia.state_code, ''), '??') AS st
                      FROM s
                      LEFT JOIN m ON m.id = s.id
                      LEFT JOIN p ON p.id = s.id
                      LEFT JOIN y ON y.id = s.id
                      LEFT JOIN ia ON ia.id = s.id
                ),
                k AS (
                    SELECT st, source, meeting_key, BOOL_OR(found) AS found,
                           MIN(at) FILTER (WHERE found) AS first_at, MAX(at) AS last_at
                      FROM j
                     WHERE (%s::text[] IS NULL OR jid = ANY(%s)) AND (%s::text[] IS NULL OR st = ANY(%s))
                     GROUP BY GROUPING SETS ((st, source, meeting_key), (st, meeting_key))
                )
                SELECT st, source, (COUNT(*) FILTER (WHERE found))::int, COUNT(*)::int,
                       (COUNT(*) FILTER (WHERE first_at >= now() - interval '24 hours'))::int, MAX(last_at)
                  FROM k GROUP BY st, source
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, source, done, asked, added, last_at in cur.fetchall():
                rec = out.setdefault(str(st), {"done": 0, "added_24h": 0, "last_at": "", "sources": {}})
                one = {"done": int(done or 0), "added_24h": int(added or 0),
                       "last_at": _iso_ts(last_at, _session_tz(conn))}
                if source is None:
                    rec.update(one)
                else:
                    rec["sources"][str(source)] = {**one, "asked": int(asked or 0)}
    except Exception as exc:
        conn.rollback()
        logger.debug("speaker-labelled transcripts unavailable: %s", exc)
    return out


def _speaker_sources(diar: dict[str, Any] | None, held: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The speaker step's line per source (#5706): how many meetings, out of how many it could cover."""
    got = (diar or {}).get("sources") or {}
    h = held or {}
    lines = []
    for key, spec in SPEAKER_SOURCES.items():
        if key not in got:
            continue
        one = got[key]
        done = int(one.get("done", 0))
        if spec["out_of"] == "transcripts":
            total = int(h.get("youtube", 0)) + int(h.get("localview", 0))
        elif spec["out_of"] == "asked":
            total = int(one.get("asked", 0))
        else:
            total = int((got.get(spec["out_of"]) or {}).get("done", 0))
        lines.append({
            "key": key, "label": spec["label"], "done": done, "total": max(done, total),
            "added_24h": int(one.get("added_24h", 0)), "last_at": one.get("last_at") or "", "schedule": spec["schedule"],
        })
    return lines


@_cached_counts
def _openpublica_places_by_state(
    conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None
) -> dict[str, int]:
    """Places whose meetings come from Open Publica, which needs no YouTube channel (#3005)."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                -- openpublica_places (#3005)
                SELECT x.state_code, COUNT(DISTINCT x.jurisdiction_id)::int
                FROM gold.openpublica_jurisdiction_crosswalk x
                WHERE x.jurisdiction_id IS NOT NULL AND COALESCE(x.state_code, '') <> ''
                  AND EXISTS (SELECT 1 FROM bronze.bronze_openpublica_meeting m WHERE m.government_id = x.government_id)
                  AND (%s::text[] IS NULL OR x.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR x.state_code = ANY(%s))
                GROUP BY 1
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            return {str(st): int(n) for st, n in cur.fetchall()}
    except Exception as exc:
        conn.rollback()
        logger.debug("Open Publica places unavailable: %s", exc)
        return {}


VIDEO_PLATFORMS = ("youtube", "granicus", "civicclerk", "cablecast", "swagit", "facebook", "vimeo", "website", "unknown")
"""Where a meeting video we hold is hosted (#3475). A hand-saved recording passes its own ``platform`` through."""


@_cached_counts
def _held_videos_by_state(
    conn: Any, jid_filter: list[str] | None, state_filter: list[str] | None
) -> dict[str, dict[str, int]]:
    """Meeting videos held per state, by platform (#3475), each video once.

    YouTube: every video catalogued in ``bronze_event_youtube``, else listed by LocalView, else with a transcript row
    (3 such videos on 2026-12-13).
    Open Publica meetings by the platform of their ``source_url`` (Granicus, CivicClerk, Cablecast, Swagit, ...),
    skipping one whose YouTube video is already counted. Hand-saved recordings (#3465) by their ``platform``.
    A LocalView-only or transcript-only video carries no jurisdiction, so a jurisdiction Filter leaves it out (#683).
    """
    out: dict[str, dict[str, int]] = {}
    try:
        with conn.cursor() as cur:
            cur.execute(
                r"""
                -- held_videos (#3475)
                WITH v AS (
                    SELECT COALESCE(NULLIF(y.state_code, ''), '??') AS st, y.jurisdiction_id,
                           'youtube'::text AS platform
                      FROM bronze.bronze_event_youtube y
                    UNION ALL
                    SELECT COALESCE(NULLIF(l.state_code, ''), '??'), NULL, 'youtube'
                      FROM bronze.bronze_events_localview l
                     WHERE NULLIF(l.datasource_id, '') IS NOT NULL
                       AND NOT EXISTS (SELECT 1 FROM bronze.bronze_event_youtube y WHERE y.video_id = l.datasource_id)
                    UNION ALL
                    SELECT '??', NULL, 'youtube'
                      FROM bronze.bronze_event_youtube_transcript t
                     WHERE NOT EXISTS (SELECT 1 FROM bronze.bronze_event_youtube y WHERE y.video_id = t.video_id)
                       AND NOT EXISTS (SELECT 1 FROM bronze.bronze_events_localview l
                                       WHERE l.datasource_id = t.video_id)
                    UNION ALL
                    SELECT COALESCE(NULLIF(x.state_code, ''), '??'), x.jurisdiction_id,
                           CASE WHEN m.source_url ~* 'youtu' THEN 'youtube'
                                WHEN m.source_url ~* 'granicus' THEN 'granicus'
                                WHEN m.source_url ~* 'civicclerk|civicplus' THEN 'civicclerk'
                                WHEN m.source_url ~* 'cablecast' THEN 'cablecast'
                                WHEN m.source_url ~* 'swagit' THEN 'swagit'
                                WHEN m.source_url ~* 'vimeo' THEN 'vimeo'
                                WHEN m.source_url ~* 'facebook|fb\.watch' THEN 'facebook'
                                WHEN NULLIF(m.source_url, '') IS NULL THEN 'unknown'
                                ELSE 'website' END
                      FROM bronze.bronze_openpublica_meeting m
                      JOIN gold.openpublica_jurisdiction_crosswalk x ON x.government_id = m.government_id
                     WHERE m.video_id IS NULL
                        OR NOT (EXISTS (SELECT 1 FROM bronze.bronze_event_youtube y WHERE y.video_id = m.video_id)
                             OR EXISTS (SELECT 1 FROM bronze.bronze_events_localview l
                                        WHERE l.datasource_id = m.video_id)
                             OR EXISTS (SELECT 1 FROM bronze.bronze_event_youtube_transcript t
                                        WHERE t.video_id = m.video_id))
                    UNION ALL
                    SELECT COALESCE(NULLIF(j.state_code, ''), '??'), r.jurisdiction_id, lower(r.platform)
                      FROM bronze.bronze_manual_recording r
                      LEFT JOIN public.jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id
                )
                SELECT v.st, v.platform, COUNT(*)::int
                FROM v
                WHERE (%s::text[] IS NULL OR v.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR v.st = ANY(%s))
                GROUP BY 1, 2
                """,
                (jid_filter, jid_filter, state_filter, state_filter),
            )
            for st, platform, n in cur.fetchall():
                rec = out.setdefault(str(st), {})
                rec[str(platform)] = rec.get(str(platform), 0) + int(n or 0)
    except Exception as exc:  # noqa: BLE001 - a table may be absent; the row falls back
        conn.rollback()
        logger.debug("held videos unavailable: %s", exc)
    return out


def _video_breakdown(vids: dict[str, int]) -> list[dict[str, Any]]:
    """One line per platform with videos (#3475): the known platforms in order, then any other, largest first."""
    known = [k for k in VIDEO_PLATFORMS if int(vids.get(k, 0)) > 0]
    other = sorted((k for k in vids if k not in VIDEO_PLATFORMS and int(vids[k]) > 0), key=lambda k: -int(vids[k]))
    return [{"entity": k, "done": int(vids[k]), "total": int(vids[k]), "failed": 0} for k in known + other]


def _stage_added_24h_all(conn: Any) -> Dict[str, int]:
    """Real rolling-24h additions across the whole warehouse for daily status reporting.

    Aligned with ``_held_transcripts_by_state`` predicates. ``discover_found`` counts
    distinct ``jurisdiction_id`` values receiving their first video in
    ``bronze.bronze_event_youtube`` (Discover loads videos directly without always
    stamping ``youtube_channel_url`` on the scraped tables, #4228).
    """
    out: Dict[str, int] = {}
    with conn.cursor() as cur:
        try:
            cur.execute(
                "SELECT COUNT(*)::int FROM bronze.bronze_event_youtube "
                "WHERE loaded_at >= now() - interval '24 hours'"
            )
            out["videos"] = int(cur.fetchone()[0] or 0)
        except Exception as exc:
            conn.rollback()
            logger.debug("24h videos count unavailable: %s", exc)
        tx_24h = 0
        tx_ok = False
        for sql in (
            "SELECT COUNT(*)::int FROM bronze.bronze_event_youtube_transcript "
            "WHERE created_at >= now() - interval '24 hours' "
            "AND COALESCE(transcript_source, '') !~ '^(tombstone|excluded)'",
            "SELECT COUNT(*)::int FROM bronze.bronze_openpublica_transcript ot "
            "JOIN bronze.bronze_openpublica_meeting m ON m.meeting_id = ot.meeting_id "
            "WHERE ot.fetched_at >= now() - interval '24 hours' "
            "AND ot.status = 'ok' "
            "AND NOT EXISTS ("
            "  SELECT 1 FROM bronze.bronze_event_youtube_transcript t "
            "  WHERE t.video_id = m.video_id"
            ")",
        ):
            try:
                cur.execute(sql)
                tx_24h += int(cur.fetchone()[0] or 0)
                tx_ok = True
            except Exception as exc:
                conn.rollback()
                logger.debug("24h transcript count unavailable: %s", exc)
        try:
            cur.execute(
                "SELECT COUNT(*)::int FROM bronze.bronze_internet_archive_transcript t "
                "LEFT JOIN public.meeting_internet_archive m ON m.identifier = t.identifier "
                "WHERE t.fetched_at >= now() - interval '24 hours' AND t.status = 'ok' "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM bronze.bronze_event_youtube_transcript y "
                "  WHERE y.video_id = COALESCE(m.youtube_video_id, right(t.identifier, 11))"
                ")"
            )
            out["transcripts_internet_archive"] = int(cur.fetchone()[0] or 0)
            tx_24h += out["transcripts_internet_archive"]
        except Exception as exc:
            conn.rollback()
            logger.debug("24h archive.org transcripts unavailable: %s", exc)
        if tx_ok:
            out["transcripts"] = tx_24h
        try:
            # Exclude places with any pre-migration-113 NULL loaded_at (unknown first-load time)
            # because MIN(loaded_at) skips NULLs and would falsely count them as newly seen.
            cur.execute(
                "SELECT COUNT(*)::int FROM ("
                "  SELECT jurisdiction_id FROM bronze.bronze_event_youtube "
                "  WHERE NULLIF(BTRIM(jurisdiction_id), '') IS NOT NULL "
                "  GROUP BY 1 "
                "  HAVING BOOL_AND(loaded_at IS NOT NULL) "
                "     AND MIN(loaded_at) >= now() - interval '24 hours'"
                ") first_seen"
            )
            out["discover_found"] = int(cur.fetchone()[0] or 0)
        except Exception as exc:
            conn.rollback()
            logger.debug("24h discover first-seen places unavailable: %s", exc)
    return out


def _discover_pace_24h(conn: Any) -> dict[str, int]:
    """Places searched, and places checked at all, in the last 24 hours under any Filter (#5149)."""
    pace = {"search": 0, "site": 0}
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name, array_agg(column_name::text)
                FROM information_schema.columns
                WHERE table_schema = 'bronze'
                  AND table_name IN ('bronze_jurisdictions_counties_scraped',
                                     'bronze_jurisdictions_municipalities_scraped',
                                     'bronze_jurisdictions_townships_scraped',
                                     'bronze_jurisdictions_school_districts_scraped',
                                     'bronze_jurisdictions_special_districts_scraped')
                  AND column_name IN ('channel_checked_at', 'site_checked_at')
                GROUP BY 1
                """
            )
            for table, cols in cur.fetchall():
                recent = {c: f"{c} >= now() - interval '24 hours'" for c in cols}
                searched = recent.get("channel_checked_at", "false")
                cur.execute(
                    f"SELECT COUNT(*) FILTER (WHERE {searched}), COUNT(*) FILTER (WHERE {' OR '.join(recent.values())})"
                    f" FROM bronze.{table}"
                )
                n_search, n_site = cur.fetchone()
                pace["search"] += int(n_search or 0)
                pace["site"] += int(n_site or 0)
    except Exception as exc:  # noqa: BLE001 - the page still loads; it just shows no ETA
        logger.debug("discover pace query failed: %s", exc)
        conn.rollback()
    return pace


def pipeline_stage_report(conn: Any, *, cohort: str | None = None) -> Dict[str, Any]:
    """
    Long-format per-state pipeline coverage from the bronze per-event stamps.

    Returns ``{"states": [...], "rows": [{scope, stage, done, total, failed,
    last_at}, ...]}`` where ``scope`` is a 2-letter state code or ``"ALL"`` (the
    national rollup). All four stages are derived from one ``GROUP BY state_code``
    over ``bronze_event_youtube`` so per-state and overall numbers are consistent
    and live (covering standalone/parallel analyze runs). Empty on pre-083 DBs.

    When ``cohort="data_centers"``, counts are limited to DC jurisdictions.
    When ``cohort="priority"``, counts are limited to the priority launch states.
    """
    out: Dict[str, Any] = {"states": [], "rows": []}

    db_tz = _session_tz(conn)

    def _iso(v: Any) -> str:
        return _iso_ts(v, db_tz)

    def _max_iso(a: str, b: str) -> str:
        return a if a >= b else b

    jid_filter, state_filter = _stage_report_filters(cohort, conn)
    if jid_filter is not None and not jid_filter:
        return out
    if state_filter is not None and not state_filter:
        return out

    jf_a: Optional[List[str]] = jid_filter
    jf_b: Optional[List[str]] = jid_filter
    sf_a: Optional[List[str]] = state_filter
    sf_b: Optional[List[str]] = state_filter

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COALESCE(NULLIF(state_code, ''), '??')                     AS st,
                    COUNT(*) FILTER (WHERE transcript_download_at IS NOT NULL)::int AS vids_ok,
                    COUNT(*) FILTER (WHERE transcript_file_error IS NOT NULL)::int  AS vids_fail,
                    COUNT(*) FILTER (WHERE policy_analysis_at IS NOT NULL)::int     AS analyses_light,
                    COUNT(*) FILTER (WHERE policy_analysis_error IS NOT NULL)::int  AS analysis_light_err,
                    COUNT(*) FILTER (WHERE policy_report_at IS NOT NULL)::int       AS reports_light,
                    COUNT(*) FILTER (WHERE policy_report_error IS NOT NULL)::int    AS report_light_err,
                    COUNT(*) FILTER (WHERE policy_analysis_full_at IS NOT NULL)::int AS analyses_full,
                    COUNT(*) FILTER (WHERE policy_analysis_full_error IS NOT NULL)::int AS analysis_full_err,
                    COUNT(*) FILTER (WHERE policy_report_full_at IS NOT NULL)::int  AS reports_full,
                    COUNT(*) FILTER (WHERE policy_report_full_error IS NOT NULL)::int AS report_full_err,
                    -- Catalog bumps last_updated; captions stamp transcript_download_at.
                    -- Videos Last activity must move for either (#757 / #761).
                    MAX(
                        CASE
                            WHEN last_updated IS NULL THEN transcript_download_at
                            WHEN transcript_download_at IS NULL THEN last_updated
                            ELSE GREATEST(last_updated, transcript_download_at)
                        END
                    )                                                          AS last_video,
                    MAX(policy_analysis_at)                                     AS last_analysis_light,
                    MAX(policy_report_at)                                       AS last_report_light,
                    MAX(policy_analysis_full_at)                                AS last_analysis_full,
                    MAX(policy_report_full_at)                                  AS last_report_full
                FROM bronze.bronze_event_youtube y
                WHERE (%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR y.state_code = ANY(%s))
                GROUP BY 1
                """,
                (jf_a, jf_b, sf_a, sf_b),
            )
            db_rows = cur.fetchall()
    except Exception as exc:
        # Pre-114 DBs lack full_* columns — retry light-only query.
        conn.rollback()
        logger.debug("pipeline_stage_report full columns unavailable, falling back: %s", exc)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        COALESCE(NULLIF(state_code, ''), '??')                     AS st,
                        COUNT(*) FILTER (WHERE transcript_download_at IS NOT NULL)::int AS vids_ok,
                        COUNT(*) FILTER (WHERE transcript_file_error IS NOT NULL)::int  AS vids_fail,
                        COUNT(*) FILTER (WHERE policy_analysis_at IS NOT NULL)::int     AS analyses_light,
                        COUNT(*) FILTER (WHERE policy_analysis_error IS NOT NULL)::int  AS analysis_light_err,
                        COUNT(*) FILTER (WHERE policy_report_at IS NOT NULL)::int       AS reports_light,
                        COUNT(*) FILTER (WHERE policy_report_error IS NOT NULL)::int    AS report_light_err,
                        0::int AS analyses_full,
                        0::int AS analysis_full_err,
                        0::int AS reports_full,
                        0::int AS report_full_err,
                        MAX(
                            CASE
                                WHEN last_updated IS NULL THEN transcript_download_at
                                WHEN transcript_download_at IS NULL THEN last_updated
                                ELSE GREATEST(last_updated, transcript_download_at)
                            END
                        )                                                          AS last_video,
                        MAX(policy_analysis_at)                                     AS last_analysis_light,
                        MAX(policy_report_at)                                       AS last_report_light,
                        NULL::timestamp AS last_analysis_full,
                        NULL::timestamp AS last_report_full
                    FROM bronze.bronze_event_youtube y
                    WHERE (%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))
                      AND (%s::text[] IS NULL OR y.state_code = ANY(%s))
                    GROUP BY 1
                    """,
                    (jf_a, jf_b, sf_a, sf_b),
                )
                db_rows = cur.fetchall()
        except Exception as exc2:
            conn.rollback()
            logger.debug("pipeline_stage_report unavailable: %s", exc2)
            return out

    # Stage 0 (channel discovery) counts governments of each type (#3072):
    # Counties, Cities, Towns and townships, School districts and Special districts (#4557). Each denominator
    # includes public.jurisdictions rows (and every special district, from public.special_districts) where
    # is_government is true, or the place
    # has a website_url or a known YouTube channel (leaving out non-government CDPs
    # and statistical townships). Per-entity rows sum back to the combined total.
    # A place is done when it has a known channel or we hold a meeting video for it (#4228): a Discover run loads
    # videos without writing the channel on the scraped row, so counting channels alone never moved. The rest is
    # split by channel_checked_at, the stamp a finished search leaves: searched with nothing found, or still to search.
    # Special districts come last: Discover searches them after every other type (#4557).
    DISCOVER_ENTITIES = ("counties", "cities", "townships", "school_districts", "special_districts")
    discover_by_state: Dict[str, Dict[str, Any]] = {}
    # Last activity: when a channel was found, or when a Discover run last tried the
    # jurisdiction, whichever is later (#770). ``activity`` is SQL from discover_last_at_sql.
    activity = discover_last_at_sql(conn)
    checked = "channel_checked_at" if "channel_checked_at" in activity else "NULL::timestamptz"
    site_chk = "site_checked_at" if "site_checked_at" in activity else "NULL::timestamptz"
    try:
        with conn.cursor() as cur:
            # Check which columns exist on optional scraped tables so pre-#3072 DBs still work.
            cur.execute(
                """
                SELECT table_name, column_name
                FROM information_schema.columns
                WHERE table_schema = 'bronze'
                  AND table_name IN ('bronze_jurisdictions_townships_scraped',
                                     'bronze_jurisdictions_school_districts_scraped',
                                     'bronze_jurisdictions_special_districts_scraped')
                  AND column_name IN ('youtube_channel_id', 'youtube_channel_url', 'channel_checked_at',
                                      'site_checked_at')
                """
            )
            extra_cols: Dict[str, set[str]] = {}
            for tname, cname in cur.fetchall():
                extra_cols.setdefault(str(tname), set()).add(str(cname))
            scraped_legs = [
                f"""
                SELECT 'county'::text AS jtype, usps, geoid,
                       (COALESCE(NULLIF(youtube_channel_id, ''), NULLIF(youtube_channel_url, '')) IS NOT NULL) AS has_ch,
                       {checked} AS checked_at, {site_chk} AS site_checked_at, {activity} AS activity_at
                  FROM bronze.bronze_jurisdictions_counties_scraped
                """,
                f"""
                SELECT 'city'::text AS jtype, usps, geoid,
                       (COALESCE(NULLIF(youtube_channel_id, ''), NULLIF(youtube_channel_url, '')) IS NOT NULL) AS has_ch,
                       {checked} AS checked_at, {site_chk} AS site_checked_at, {activity} AS activity_at
                  FROM bronze.bronze_jurisdictions_municipalities_scraped
                """,
            ]
            for tbl_name, jtype_lit in (
                ("bronze_jurisdictions_townships_scraped", "town"),
                ("bronze_jurisdictions_school_districts_scraped", "school_district"),
                ("bronze_jurisdictions_special_districts_scraped", "special_district"),
            ):
                cols_present = extra_cols.get(tbl_name, set())
                if {"youtube_channel_id", "youtube_channel_url"}.issubset(cols_present):
                    leg_activity = _discover_activity_expr(cols_present)
                    leg_checked = (
                        "channel_checked_at" if "channel_checked_at" in cols_present else "NULL::timestamptz"
                    )
                    leg_site_chk = (
                        "site_checked_at" if "site_checked_at" in cols_present else "NULL::timestamptz"
                    )
                    scraped_legs.append(
                        f"""
                        SELECT '{jtype_lit}'::text AS jtype, usps, geoid,
                               (COALESCE(NULLIF(youtube_channel_id, ''), NULLIF(youtube_channel_url, '')) IS NOT NULL) AS has_ch,
                               {leg_checked} AS checked_at, {leg_site_chk} AS site_checked_at, {leg_activity} AS activity_at
                          FROM bronze.{tbl_name}
                        """
                    )
            scraped_union = "\nUNION ALL\n".join(scraped_legs)
            jf_a = jid_filter
            jf_b = jid_filter
            # #5079: for the large cities only recent meetings count; a channel on file can be the wrong one.
            recent_only = recent_only_cohort(cohort)
            found = "h.jurisdiction_id IS NOT NULL"
            has_channel = "(COALESCE(s.has_ch, false) OR c.jurisdiction_id IS NOT NULL)"
            if not recent_only:
                found = f"COALESCE(s.has_ch, false) OR c.jurisdiction_id IS NOT NULL OR {found}"
            cur.execute(
                f"""
                WITH scraped AS (
                    {scraped_union}
                ),
                known_ch AS (
                    SELECT DISTINCT jurisdiction_id
                    FROM intermediate.int_events_channels
                    WHERE jurisdiction_id IS NOT NULL
                ),
                held AS (
                    {held_places_sql(conn, recent_only=recent_only)}
                ),
                govs AS (
                    {governments_sql(conn)}
                )
                SELECT
                    j.state_code AS st,
                    CASE j.jurisdiction_type
                        WHEN 'county' THEN 'counties'
                        WHEN 'city' THEN 'cities'
                        WHEN 'town' THEN 'townships'
                        WHEN 'school_district' THEN 'school_districts'
                        WHEN 'special_district' THEN 'special_districts'
                    END AS entity,
                    COUNT(*)::int AS total,
                    COUNT(*) FILTER (
                        WHERE {found}
                    )::int AS done,
                    COUNT(*) FILTER (
                        WHERE NOT ({found})
                          AND NOT {has_channel}
                          AND s.checked_at IS NOT NULL
                    )::int AS searched_none,
                    -- #5149: a channel on file but no recent meetings. Discover skips it, so it isn't "not searched".
                    COUNT(*) FILTER (WHERE NOT ({found}) AND {has_channel})::int AS needs_channel,
                    MAX(s.activity_at) AS last_at,
                    -- #4593: places whose search finished in the last 24 hours, and since the quota day began.
                    COUNT(*) FILTER (WHERE s.checked_at >= now() - interval '24 hours')::int AS searched_24h,
                    COUNT(*) FILTER (WHERE s.checked_at >= {_MIDNIGHT_PACIFIC_SQL})::int AS searched_today,
                    -- #4686: free website/handle checks done, places waiting only for a search, and 24h site-check pace.
                    COUNT(*) FILTER (
                        WHERE {found}
                           OR {has_channel}
                           OR s.site_checked_at IS NOT NULL
                           OR s.checked_at IS NOT NULL
                    )::int AS site_checked,
                    COUNT(*) FILTER (
                        WHERE NOT ({found})
                          AND NOT {has_channel}
                          AND s.site_checked_at IS NOT NULL
                          AND s.checked_at IS NULL
                    )::int AS waiting_for_search,
                    COUNT(*) FILTER (
                        WHERE s.site_checked_at >= now() - interval '24 hours'
                           OR s.checked_at >= now() - interval '24 hours'
                    )::int AS site_checked_24h
                FROM govs j
                LEFT JOIN scraped s
                  ON s.jtype = j.jurisdiction_type
                 AND s.usps = j.state_code
                 AND s.geoid = j.geoid
                LEFT JOIN known_ch c
                  ON c.jurisdiction_id = j.jurisdiction_id
                LEFT JOIN held h
                  ON h.jurisdiction_id = j.jurisdiction_id
                WHERE j.jurisdiction_type IN ('county', 'city', 'town', 'school_district', 'special_district')
                  AND COALESCE(j.state_code, '') <> ''
                  AND (
                      COALESCE(j.is_government, false)
                      OR NULLIF(j.website_url, '') IS NOT NULL
                      OR COALESCE(s.has_ch, false)
                      OR c.jurisdiction_id IS NOT NULL
                      OR h.jurisdiction_id IS NOT NULL
                  )
                  AND (%s::text[] IS NULL OR j.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR j.state_code = ANY(%s))
                GROUP BY 1, 2
                """,
                (jf_a, jf_b, sf_a, sf_b),
            )
            for (
                st, entity, total, done, searched_none, needs_channel, last_at,
                searched_24h, searched_today, site_checked, waiting_for_search, site_checked_24h,
            ) in cur.fetchall():
                rec = discover_by_state.setdefault(
                    str(st), {"total": 0, "done": 0, "searched_none": 0, "last_at": "", "breakdown": {}}
                )
                rec["total"] += int(total)
                rec["done"] += int(done)
                rec["searched_none"] += int(searched_none)
                rec["needs_channel"] = int(rec.get("needs_channel") or 0) + int(needs_channel or 0)
                rec["searched_24h"] = int(rec.get("searched_24h") or 0) + int(searched_24h or 0)
                rec["searched_today"] = int(rec.get("searched_today") or 0) + int(searched_today or 0)
                rec["site_checked"] = int(rec.get("site_checked") or 0) + int(site_checked or 0)
                rec["waiting_for_search"] = int(rec.get("waiting_for_search") or 0) + int(waiting_for_search or 0)
                rec["site_checked_24h"] = int(rec.get("site_checked_24h") or 0) + int(site_checked_24h or 0)
                rec["last_at"] = _max_iso(rec["last_at"], _iso(last_at))
                rec["breakdown"][str(entity)] = {
                    "entity": str(entity), "total": int(total), "done": int(done),
                }
    except Exception as exc:
        logger.debug("discover public.jurisdictions query fell back to scraped tables: %s", exc)
        conn.rollback()  # public.jurisdictions absent (e.g. minimal test DB) — fall back to scraped tables
        try:
            with conn.cursor() as cur:
                if jid_filter is not None:
                    cur.execute(
                        f"""
                        SELECT j.state_code AS st, s.entity,
                            COUNT(*)::int AS total,
                            COUNT(*) FILTER (
                                WHERE COALESCE(NULLIF(s.youtube_channel_id, ''),
                                               NULLIF(s.youtube_channel_url, '')) IS NOT NULL
                            )::int AS done,
                            COUNT(*) FILTER (
                                WHERE COALESCE(NULLIF(s.youtube_channel_id, ''),
                                               NULLIF(s.youtube_channel_url, '')) IS NULL
                                  AND s.checked_at IS NOT NULL
                            )::int AS searched_none,
                            MAX(s.activity_at) AS last_at
                        FROM (
                            SELECT usps, geoid, youtube_channel_id, youtube_channel_url,
                                   {checked} AS checked_at, {activity} AS activity_at, 'counties' AS entity
                              FROM bronze.bronze_jurisdictions_counties_scraped
                            UNION ALL
                            SELECT usps, geoid, youtube_channel_id, youtube_channel_url,
                                   {checked} AS checked_at, {activity} AS activity_at, 'municipalities' AS entity
                              FROM bronze.bronze_jurisdictions_municipalities_scraped
                        ) s
                        JOIN intermediate.int_jurisdictions j
                          ON j.geoid = s.geoid AND j.state_code = s.usps
                        WHERE COALESCE(s.usps, '') <> ''
                          AND j.jurisdiction_id = ANY(%s)
                          AND (%s::text[] IS NULL OR j.state_code = ANY(%s))
                        GROUP BY j.state_code, s.entity
                        """,
                        (jid_filter, sf_a, sf_b),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT s.usps AS st, s.entity,
                            COUNT(*)::int AS total,
                            COUNT(*) FILTER (
                                WHERE COALESCE(NULLIF(s.youtube_channel_id, ''),
                                               NULLIF(s.youtube_channel_url, '')) IS NOT NULL
                            )::int AS done,
                            COUNT(*) FILTER (
                                WHERE COALESCE(NULLIF(s.youtube_channel_id, ''),
                                               NULLIF(s.youtube_channel_url, '')) IS NULL
                                  AND s.checked_at IS NOT NULL
                            )::int AS searched_none,
                            MAX(activity_at) AS last_at
                        FROM (
                            SELECT usps, geoid, youtube_channel_id, youtube_channel_url,
                                   {checked} AS checked_at, {activity} AS activity_at, 'counties' AS entity
                              FROM bronze.bronze_jurisdictions_counties_scraped
                            UNION ALL
                            SELECT usps, geoid, youtube_channel_id, youtube_channel_url,
                                   {checked} AS checked_at, {activity} AS activity_at, 'municipalities' AS entity
                              FROM bronze.bronze_jurisdictions_municipalities_scraped
                        ) s
                        WHERE COALESCE(s.usps, '') <> ''
                          AND (%s::text[] IS NULL OR s.usps = ANY(%s))
                        GROUP BY s.usps, s.entity
                        """,
                        (sf_a, sf_b),
                    )
                for st, entity, total, done, searched_none, last_at in cur.fetchall():
                    rec = discover_by_state.setdefault(
                        str(st), {"total": 0, "done": 0, "searched_none": 0, "last_at": "", "breakdown": {}}
                    )
                    rec["total"] += int(total)
                    rec["done"] += int(done)
                    rec["searched_none"] += int(searched_none)
                    rec["last_at"] = _max_iso(rec["last_at"], _iso(last_at))
                    rec["breakdown"][str(entity)] = {
                        "entity": str(entity), "total": int(total), "done": int(done),
                    }
        except Exception:
            conn.rollback()  # scraped tables absent — discover stage degrades to zeros

    # Transcript coverage for the *YouTube pipeline* only: same population as the
    # Videos stage (bronze_event_youtube rows we attempted captions for). Using
    # int_events_union here inflated Data centers (and other filters) to include
    # LocalView/CivicSearch candidates (~142k) while Videos stayed ~13k (#683).
    # total = attempted downloads; done = those with a landed transcript row.
    tx_by_state: Dict[str, Dict[str, Any]] = {}
    tx_unknown_total = 0
    tx_unknown_done = 0
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT
                    COALESCE(NULLIF(y.state_code, ''), '??')   AS st,
                    COUNT(*)::int                              AS total,
                    COUNT(t.video_id)::int                     AS done,
                    MAX(COALESCE(t.last_updated, t.created_at)) AS last_at
                FROM bronze.bronze_event_youtube y
                LEFT JOIN bronze.bronze_event_youtube_transcript t
                    ON t.video_id = y.video_id
                WHERE {_PIPELINE_REPORT_ATTEMPTED_PREDICATE}
                  AND (%s::text[] IS NULL OR y.jurisdiction_id = ANY(%s))
                  AND (%s::text[] IS NULL OR y.state_code = ANY(%s))
                GROUP BY 1
                """,
                (jf_a, jf_b, sf_a, sf_b),
            )
            for st, total, done, last_at in cur.fetchall():
                if str(st) == "??":
                    tx_unknown_total += int(total)
                    tx_unknown_done += int(done)
                else:
                    tx_by_state[str(st)] = {
                        "done": int(done), "total": int(total), "last_at": _iso(last_at),
                    }
    except Exception:
        conn.rollback()  # transcript table absent — coverage degrades to zeros

    # Every transcript we hold, by source (#3005): YouTube captions we fetched, LocalView's, and Open Publica's
    # (an Open Publica meeting that is also a YouTube transcript counts once). And every meeting with a reading:
    # a Jev screen / topic lean / proposition, or a lite Part 1 stamp. A video's state comes from
    # bronze_event_youtube, else LocalView. LocalView carries no jurisdiction_id, so a jurisdiction Filter leaves
    # it out rather than inflating the cohort (#683).
    held_by_state = _held_transcripts_by_state(conn, jid_filter, state_filter)
    readings_by_state = _readings_by_state(conn, jid_filter, state_filter)
    diarized_by_state = _diarized_by_state(conn, jid_filter, state_filter)
    op_places_by_state = _openpublica_places_by_state(conn, jid_filter, state_filter)
    # Every meeting video we hold, by platform (#3475): YouTube, and Open Publica's Granicus, CivicClerk, ...
    videos_by_state = _held_videos_by_state(conn, jid_filter, state_filter)
    for st, n in op_places_by_state.items():
        rec = discover_by_state.setdefault(st, {"total": 0, "done": 0, "last_at": "", "breakdown": {}})
        rec["breakdown"]["openpublica"] = {"entity": "openpublica", "total": n, "done": n}

    pace = _discover_pace_24h(conn)

    def _discover_row(scope: str, disc: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        d = disc or {"total": 0, "done": 0, "last_at": "", "breakdown": {}}
        bd = d.get("breakdown") or {}
        breakdown = [
            {
                "entity": e,
                "done": int(bd[e]["done"]),
                "total": int(bd[e]["total"]),
                "failed": max(0, int(bd[e]["total"]) - int(bd[e]["done"])),
            }
            for e in (*DISCOVER_ENTITIES, "municipalities", "openpublica")
            if e in bd
        ]
        failed = max(0, d["total"] - d["done"])
        searched_none = min(failed, int(d.get("searched_none") or 0))
        needs_channel = min(failed - searched_none, int(d.get("needs_channel") or 0))
        return {
            "scope": scope, "stage": "discover", "done": d["done"], "total": d["total"],
            "failed": failed, "last_at": d["last_at"],
            # #4228: the two halves of failed. A place whose search was skipped for quota is not searched yet.
            "searched_none": searched_none, "needs_channel": needs_channel,
            "not_searched": failed - searched_none - needs_channel,
            # #4593: the Discover pace; the route turns these into the row's ETA (api/batch_jobs/discover_eta.py).
            "searched_24h": int(d.get("searched_24h") or 0),
            "searched_today": int(d.get("searched_today") or 0),
            # #4686: free website/handle checks vs places waiting only for a YouTube search.
            "site_checked": int(d.get("site_checked") or 0),
            "waiting_for_search": int(d.get("waiting_for_search") or 0),
            "site_checked_24h": int(d.get("site_checked_24h") or 0),
            # #5149: the ETA's pace is over every place, not the Filter's own, which runs dry as its list empties.
            "pace_search_24h": pace["search"],
            "pace_site_24h": pace["site"],
            "breakdown": breakdown,
        }

    def _stage_rows(
        scope: str,
        rec: Dict[str, Any],
        disc: Optional[Dict[str, Any]],
        tx: Dict[str, Any],
        held: dict[str, Any] | None = None,
        reads: dict[str, Any] | None = None,
        vids: dict[str, int] | None = None,
        diar: dict[str, Any] | None = None,
    ) -> List[Dict[str, Any]]:
        ok = int(rec["vids_ok"])
        fail = int(rec["vids_fail"])
        attempted = ok + fail
        lv = rec["last_video"]
        la_l = rec["last_analysis_light"]
        lr_l = rec["last_report_light"]
        la_f = rec["last_analysis_full"]
        lr_f = rec["last_report_full"]
        # videos: YouTube download stamps (ok / attempted). transcripts: landed
        # rows over that same attempted set. Light + full analysis are both
        # warehouse coverage over transcripts (#755 / #766). Reports are
        # denominated by their matching analysis tier. Full analysis must NOT
        # use light as its denominator: pre-split deep Part 1 rows were moved
        # onto full stamps without a light stamp (#766), which would otherwise
        # show Analysis full at ~100% while light is a few percent.
        tx_done = int(tx.get("done", 0))
        tx_total = max(int(tx.get("total", 0)), tx_done)
        tx_last = tx.get("last_at") or ""
        lite_stamps = int(rec["analyses_light"])
        reports_light = int(rec["reports_light"])
        # Transcripts held (#3005): every source. Still to fetch = attempted YouTube videos with none yet.
        h = held or {}
        held_n = sum(int(h.get(k, 0)) for k in HELD_SOURCES)
        tx_missing = max(0, tx_total - tx_done)
        tx_breakdown = [
            {"entity": k, "done": int(h.get(k, 0)), "total": int(h.get(k, 0)), "failed": 0}
            for k in HELD_SOURCES if int(h.get(k, 0)) > 0
        ]
        if held_n:
            tx_done, tx_total = held_n, held_n + tx_missing
            tx_last = max(tx_last, h.get("last_at") or "")
        # Analysis light (#3005): meetings with a Jev reading or a lite Part 1 stamp.
        rd = reads or {}
        analyses_light = max(int(rd.get("done", 0)), lite_stamps)
        la_l = max(la_l or "", rd.get("last_at") or "")
        an_breakdown = [
            {"entity": "jev", "done": int(rd.get("jev", 0)), "total": int(rd.get("jev", 0)), "failed": 0},
            {"entity": "lite", "done": lite_stamps, "total": lite_stamps, "failed": 0},
        ] if rd else []
        analyses_full = int(rec["analyses_full"])
        reports_full = int(rec["reports_full"])
        # Videos (#3475): every meeting video held, by platform. Before, this row was the YouTube caption-fetch
        # stamps (ok / attempted), which most LocalView transcripts also carry; that stays only as a fallback.
        vid_breakdown = _video_breakdown(vids or {})
        vid_n = sum(b["done"] for b in vid_breakdown)
        videos_row: dict[str, Any] = (
            {"scope": scope, "stage": "videos", "done": vid_n, "total": vid_n, "failed": fail, "last_at": lv,
             "breakdown": vid_breakdown}
            if vid_n
            else {"scope": scope, "stage": "videos", "done": ok, "total": attempted, "failed": fail, "last_at": lv}
        )
        return [
            _discover_row(scope, disc),
            videos_row,
            {"scope": scope, "stage": "transcripts", "done": tx_done, "total": tx_total,
             "failed": fail, "last_at": tx_last or lv,
             **({"breakdown": tx_breakdown} if tx_breakdown else {})},
            # #3493, #5706: meetings we know the speakers of, from any source, over the transcripts held.
            {"scope": scope, "stage": "transcripts_diarized", "done": int((diar or {}).get("done", 0)),
             "total": max(tx_done, int((diar or {}).get("done", 0))), "failed": 0,
             "last_at": (diar or {}).get("last_at") or "",
             **({"sources": speaker_lines} if (speaker_lines := _speaker_sources(diar, held)) else {})},
            {"scope": scope, "stage": "analyses_light", "done": analyses_light,
             "total": max(tx_done, analyses_light),
             "failed": int(rec["analysis_light_err"]), "last_at": la_l,
             **({"breakdown": an_breakdown} if an_breakdown else {})},
            {"scope": scope, "stage": "reports_light", "done": reports_light,
             "total": max(lite_stamps, reports_light),
             "failed": int(rec["report_light_err"]), "last_at": lr_l},
            {"scope": scope, "stage": "analyses_full", "done": analyses_full,
             "total": max(tx_done, analyses_full),
             "failed": int(rec["analysis_full_err"]), "last_at": la_f},
            {"scope": scope, "stage": "reports_full", "done": reports_full,
             "total": max(analyses_full, reports_full),
             "failed": int(rec["report_full_err"]), "last_at": lr_f},
        ]

    cols = (
        "st", "vids_ok", "vids_fail",
        "analyses_light", "analysis_light_err", "reports_light", "report_light_err",
        "analyses_full", "analysis_full_err", "reports_full", "report_full_err",
        "last_video", "last_analysis_light", "last_report_light",
        "last_analysis_full", "last_report_full",
    )
    yt_by_state: Dict[str, Dict[str, Any]] = {}
    for r in db_rows:
        rec = dict(zip(cols, r))
        for tk in (
            "last_video",
            "last_analysis_light",
            "last_report_light",
            "last_analysis_full",
            "last_report_full",
        ):
            rec[tk] = _iso(rec[tk])
        yt_by_state[str(rec["st"])] = rec

    _zero_rec = {
        "vids_ok": 0, "vids_fail": 0,
        "analyses_light": 0, "analysis_light_err": 0,
        "reports_light": 0, "report_light_err": 0,
        "analyses_full": 0, "analysis_full_err": 0,
        "reports_full": 0, "report_full_err": 0,
        "last_video": "", "last_analysis_light": "", "last_report_light": "",
        "last_analysis_full": "", "last_report_full": "",
    }

    rows: List[Dict[str, Any]] = []
    states: List[str] = []
    totals = {
        k: 0
        for k in (
            "vids_ok", "vids_fail",
            "analyses_light", "analysis_light_err",
            "reports_light", "report_light_err",
            "analyses_full", "analysis_full_err",
            "reports_full", "report_full_err",
        )
    }
    last = {
        "last_video": "",
        "last_analysis_light": "",
        "last_report_light": "",
        "last_analysis_full": "",
        "last_report_full": "",
    }
    tx_totals = {"done": 0, "total": 0, "last_at": ""}

    # Surface every state that has entered the pipeline (any attempted YouTube
    # video) OR that has at least one landed transcript — the latter covers
    # LocalView/union states with no bronze_event_youtube rows.
    candidate_states = {
        st for st, rec in yt_by_state.items()
        if int(rec["vids_ok"]) + int(rec["vids_fail"]) > 0
    } | {
        st for st, tx in tx_by_state.items()
        if int(tx.get("done", 0)) > 0 or int(tx.get("total", 0)) > 0
    }
    candidate_states |= {st for st, h in held_by_state.items() if any(h.get(k) for k in HELD_SOURCES)}
    candidate_states |= {st for st, r in readings_by_state.items() if r.get("done")}
    candidate_states |= {st for st, v in videos_by_state.items() if any(v.values())}
    candidate_states.discard("??")

    # The ALL rollup takes every state's held transcripts and readings, the state-less ones included.
    held_all: dict[str, Any] = {k: 0 for k in HELD_SOURCES}
    held_all["last_at"] = ""
    for h in held_by_state.values():
        for k in HELD_SOURCES:
            held_all[k] += int(h.get(k, 0))
        held_all["last_at"] = _max_iso(held_all["last_at"], h.get("last_at") or "")
    reads_all: dict[str, Any] = {"done": 0, "jev": 0, "last_at": ""}
    for r in readings_by_state.values():
        reads_all["done"] += int(r.get("done", 0))
        reads_all["jev"] += int(r.get("jev", 0))
        reads_all["last_at"] = _max_iso(reads_all["last_at"], r.get("last_at") or "")
    diar_all: dict[str, Any] = {"done": 0, "added_24h": 0, "last_at": "", "sources": {}}
    for d in diarized_by_state.values():
        for into, one in [(diar_all, d)] + [
            (diar_all["sources"].setdefault(k, {"done": 0, "asked": 0, "added_24h": 0, "last_at": ""}), src)
            for k, src in (d.get("sources") or {}).items()
        ]:
            into["done"] += int(one.get("done", 0))
            into["added_24h"] += int(one.get("added_24h", 0))
            if "asked" in into:
                into["asked"] += int(one.get("asked", 0))
            into["last_at"] = _max_iso(into["last_at"], one.get("last_at") or "")
    vids_all: dict[str, int] = {}
    for v in videos_by_state.values():
        for k, n in v.items():
            vids_all[k] = vids_all.get(k, 0) + int(n)

    for st in sorted(candidate_states):
        rec = yt_by_state.get(st, dict(_zero_rec))
        tx = tx_by_state.get(st, {"done": 0, "total": 0, "last_at": ""})
        for nk in totals:
            totals[nk] += int(rec[nk])
        for tk in last:
            last[tk] = _max_iso(last[tk], rec[tk])
        tx_totals["done"] += int(tx.get("done", 0))
        tx_totals["total"] += int(tx.get("total", 0))
        tx_totals["last_at"] = _max_iso(tx_totals["last_at"], tx.get("last_at") or "")
        states.append(st)
        rows.extend(
            _stage_rows(
                st, rec, discover_by_state.get(st), tx, held_by_state.get(st), readings_by_state.get(st),
                videos_by_state.get(st), diarized_by_state.get(st),
            )
        )

    disc_all: Dict[str, Any] = {"total": 0, "done": 0, "searched_none": 0, "last_at": "", "breakdown": {}}
    for st in states:
        d = discover_by_state.get(st)
        if d:
            disc_all["total"] += d["total"]
            disc_all["done"] += d["done"]
            disc_all["searched_none"] += int(d.get("searched_none") or 0)
            for k in (
                "searched_24h", "searched_today", "site_checked", "waiting_for_search", "site_checked_24h",
                "needs_channel",
            ):
                disc_all[k] = int(disc_all.get(k) or 0) + int(d.get(k) or 0)
            disc_all["last_at"] = _max_iso(disc_all["last_at"], d["last_at"])
            for e, b in (d.get("breakdown") or {}).items():
                agg = disc_all["breakdown"].setdefault(
                    e, {"entity": e, "total": 0, "done": 0}
                )
                agg["total"] += int(b["total"])
                agg["done"] += int(b["done"])
    # Stateless candidates (CivicSearch school meetings etc. carry no state_code)
    # have no per-state row; fold their coverage into the ALL transcripts numbers
    # so the headline reflects the whole candidate set.
    tx_totals["total"] += tx_unknown_total
    tx_totals["done"] += tx_unknown_done
    all_rows = _stage_rows(
        "ALL", {**totals, **last}, disc_all, tx_totals,
        held_all if any(held_all[k] for k in HELD_SOURCES) else None,
        reads_all if reads_all["done"] else None,
        vids_all,
        diar_all,
    )
    for r in all_rows:
        if r["stage"] == "transcripts_diarized" and r.get("sources"):
            r["added_24h"] = diar_all["added_24h"]
    # Attach real rolling-24h additions on the national ALL rollup only (never mix
    # warehouse-wide counts onto a cohort-filtered ALL row).
    if not cohort or (cohort or "").strip().lower() == "all":
        try:
            added_24h = _stage_added_24h_all(conn)
            for r in all_rows:
                st_name = r.get("stage")
                if st_name == "videos" and "videos" in added_24h:
                    r["added_24h"] = added_24h["videos"]
                elif st_name == "transcripts" and "transcripts" in added_24h:
                    r["added_24h"] = added_24h["transcripts"]
                    for b in r.get("breakdown") or []:
                        if b["entity"] == "internet_archive":
                            b["added_24h"] = added_24h.get("transcripts_internet_archive", 0)
                elif st_name == "discover" and "discover_found" in added_24h:
                    r["discover_found_24h"] = added_24h["discover_found"]
        except Exception as exc:
            conn.rollback()
            logger.debug("rolling 24h stage counts unavailable: %s", exc)
    rows = all_rows + rows
    out["states"] = sorted(states)
    out["rows"] = rows
    out["timing"] = _stage_timing(conn, jid_filter, state_filter)
    # #678: what the stage rows and their timing cover. The dashboard's headline totals (``summary.totals``) are
    # always every batch and every place; the page labels them so when a cohort is selected.
    out["scope"] = (cohort or "").strip().lower() or "all"
    return out


def dashboard_stage_report(*, cohort: str | None = None) -> Dict[str, Any]:
    """Open a connection and return the per-state pipeline report (empty on error)."""
    try:
        with get_db_connection() as conn:
            ensure_batch_job_tables(conn)
            return pipeline_stage_report(conn, cohort=cohort)
    except Exception as exc:
        logger.debug("dashboard_stage_report unavailable: %s", exc)
        return {"states": [], "rows": []}


def aggregate_dashboard_totals_from_db(*, limit: int = 30) -> Dict[str, Any]:
    """Sum numeric fields from ``summary`` JSONB across recent batches (no payload)."""
    # Reap abandoned ``running`` rows first so the ``running`` count below (and any
    # per-batch meta read for the same dashboard tick) reflects real liveness.
    reap_stale_running_batches(limit=limit)
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                WITH recent AS (
                    SELECT status, config, summary, updated_at
                    FROM bronze.youtube_batch_job_runs
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT %s
                )
                SELECT
                    COUNT(*)::int AS batches,
                    COUNT(*) FILTER (WHERE status = 'running')::int AS running,
                    COALESCE(SUM((summary->>'processed_jurisdictions')::int), 0)
                        AS processed_jurisdictions,
                    COALESCE(SUM((summary->>'failed_jurisdictions')::int), 0)
                        AS failed_jurisdictions,
                    COALESCE(SUM((summary->>'remaining_jurisdictions')::int), 0)
                        AS remaining_jurisdictions,
                    COALESCE(SUM((summary->>'videos_ok')::int), 0) AS videos_ok,
                    COALESCE(SUM((summary->>'videos_fail')::int), 0) AS videos_fail,
                    COALESCE(SUM((summary->>'files_transcripts')::int), 0)
                        AS files_transcripts,
                    COALESCE(SUM((summary->>'files_transcripts_disk')::int), 0)
                        AS files_transcripts_disk,
                    COALESCE(SUM((summary->>'bronze_download_rows')::int), 0)
                        AS bronze_download_rows,
                    COALESCE(SUM((summary->>'files_analysis')::int), 0) AS files_analysis,
                    COALESCE(SUM((summary->>'files_reports')::int), 0) AS files_reports,
                    COALESCE(SUM((summary->>'transcript_seconds')::float), 0)
                        AS transcript_seconds,
                    MAX(updated_at) AS last_updated
                FROM recent
                """,
                (limit,),
            )
            row = cur.fetchone() or {}
            recent_events = policy_event_counts_24h(conn)
    totals = {
        "batches": int(row.get("batches") or 0),
        "running": int(row.get("running") or 0),
        "states": 0,
        "states_planned": 0,
        "states_started": 0,
        "states_completed": 0,
        "processed_jurisdictions": int(row.get("processed_jurisdictions") or 0),
        "failed_jurisdictions": int(row.get("failed_jurisdictions") or 0),
        "remaining_jurisdictions": int(row.get("remaining_jurisdictions") or 0),
        "videos_ok": int(row.get("videos_ok") or 0),
        "videos_fail": int(row.get("videos_fail") or 0),
        "videos_attempted": 0,
        "files_transcripts": int(row.get("files_transcripts") or 0),
        "files_transcripts_disk": int(row.get("files_transcripts_disk") or 0),
        "transcript_hours": round(float(row.get("transcript_seconds") or 0) / 3600.0, 2),
        "bronze_download_rows": int(row.get("bronze_download_rows") or 0),
        "files_analysis": int(row.get("files_analysis") or 0),
        "files_reports": int(row.get("files_reports") or 0),
        # Rolling 24h throughput from per-event bronze stamps (migration 083); covers
        # both batch and standalone runs, unlike the batch-scoped disk-scan counters.
        "files_analysis_recent": int(recent_events.get("analysis") or 0),
        "files_reports_recent": int(recent_events.get("reports") or 0),
        "files_analysis_errors_recent": int(recent_events.get("analysis_errors") or 0),
        "files_reports_errors_recent": int(recent_events.get("reports_errors") or 0),
        # Most recent stamp per step (all time) for the dashboard "ago" cards.
        "last_transcript_at": recent_events.get("last_transcript_at") or "",
        "last_analysis_at": recent_events.get("last_analysis_at") or "",
        "last_report_at": recent_events.get("last_report_at") or "",
    }
    # Prefer the live, de-duplicated bronze-stamp totals for the pipeline cards and
    # progress %: summing per-batch disk scans inflates transcripts (overlapping
    # batches) and goes stale for analysis/reports. Only override when the stamps
    # have data, so a pre-083 DB still shows the batch-summary fallback.
    transcripts_total = int(recent_events.get("transcripts_total") or 0)
    analysis_total = int(recent_events.get("analysis_total") or 0)
    reports_total = int(recent_events.get("reports_total") or 0)
    if transcripts_total > 0:
        totals["files_transcripts_disk"] = transcripts_total
    if analysis_total > 0:
        totals["files_analysis"] = analysis_total
    if reports_total > 0:
        totals["files_reports"] = reports_total
    last_updated = row.get("last_updated")
    totals["last_activity_at"] = _iso_ts(last_updated)
    return totals


def list_jurisdiction_rows_from_db(
    batch_id: str,
    state_code: str,
) -> List[Dict[str, Any]]:
    """
    Extract slim jurisdiction rows for one state via JSONB (no per-video arrays).
    """
    st = (state_code or "").strip().upper()
    if not st:
        return []
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT COALESCE(
                    jsonb_agg(sub.row ORDER BY sub.sort_name),
                    '[]'::jsonb
                ) AS jurisdictions
                FROM (
                    SELECT
                        jsonb_build_object(
                            'state_code', elem->>'state_code',
                            'jurisdiction_id', elem->>'jurisdiction_id',
                            'jurisdiction_name', elem->>'jurisdiction_name',
                            'status', COALESCE(NULLIF(elem->>'status', ''), 'pending'),
                            'started_at', COALESCE(elem->>'started_at', ''),
                            'updated_at', COALESCE(elem->>'updated_at', ''),
                            'finished_at', COALESCE(elem->>'finished_at', ''),
                            'elapsed_seconds',
                                COALESCE((elem->>'elapsed_seconds')::float, 0),
                            'exit_code', COALESCE((elem->>'exit_code')::int, 0),
                            'stats', COALESCE(elem->'stats', '{}'::jsonb),
                            'file_counts', COALESCE(elem->'file_counts', '{}'::jsonb),
                            'current_video_id', COALESCE(elem->>'current_video_id', ''),
                            'current_video_title', COALESCE(elem->>'current_video_title', ''),
                            'current_video_started_at',
                                COALESCE(elem->>'current_video_started_at', ''),
                            'videos', '[]'::jsonb
                        ) AS row,
                        lower(
                            COALESCE(
                                elem->>'jurisdiction_name',
                                elem->>'jurisdiction_id',
                                ''
                            )
                        ) AS sort_name
                    FROM bronze.youtube_batch_job_runs b,
                         jsonb_array_elements(
                             CASE
                                 WHEN jsonb_typeof(b.payload->'jurisdictions') = 'array'
                                 THEN b.payload->'jurisdictions'
                                 ELSE '[]'::jsonb
                             END
                         ) elem
                    WHERE b.batch_id = %s
                      AND UPPER(COALESCE(elem->>'state_code', '')) = %s
                ) sub
                """,
                (batch_id, st),
            )
            row = cur.fetchone()
    raw = row.get("jurisdictions") if row else []
    if isinstance(raw, str):
        raw = json.loads(raw)
    if not isinstance(raw, list):
        return []
    return [dict(x) for x in raw if isinstance(x, dict)]


def running_batch_activity_from_db() -> Optional[Dict[str, Any]]:
    """Active in-flight rows for the running batch (JSONB projection; no full payload parse)."""
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    b.batch_id,
                    COALESCE(
                        jsonb_agg(sub.row ORDER BY sub.sort_key),
                        '[]'::jsonb
                    ) AS jurisdictions
                FROM bronze.youtube_batch_job_runs b
                LEFT JOIN LATERAL (
                    SELECT
                        jsonb_build_object(
                            'state_code', elem->>'state_code',
                            'jurisdiction_id', elem->>'jurisdiction_id',
                            'jurisdiction_name', elem->>'jurisdiction_name',
                            'status', COALESCE(elem->>'status', 'running'),
                            'updated_at', COALESCE(elem->>'updated_at', ''),
                            'current_video_id', COALESCE(elem->>'current_video_id', ''),
                            'current_video_title', COALESCE(elem->>'current_video_title', ''),
                            'current_video_started_at',
                                COALESCE(elem->>'current_video_started_at', ''),
                            'videos', '[]'::jsonb
                        ) AS row,
                        COALESCE(elem->>'current_video_started_at', elem->>'started_at', '')
                            AS sort_key
                    FROM jsonb_array_elements(
                        CASE
                            WHEN jsonb_typeof(b.payload->'jurisdictions') = 'array'
                            THEN b.payload->'jurisdictions'
                            ELSE '[]'::jsonb
                        END
                    ) elem
                    WHERE LOWER(COALESCE(elem->>'status', '')) = 'running'
                       OR COALESCE(elem->>'current_video_id', '') <> ''
                ) sub ON TRUE
                WHERE b.status = 'running'
                GROUP BY b.batch_id
                ORDER BY MAX(b.updated_at) DESC NULLS LAST
                LIMIT 1
                """
            )
            row = cur.fetchone()
    if not row:
        return None
    jurs = row.get("jurisdictions") or []
    if isinstance(jurs, str):
        jurs = json.loads(jurs)
    if not isinstance(jurs, list) or not jurs:
        return None
    return {"batch_id": row["batch_id"], "jurisdictions": [dict(x) for x in jurs if isinstance(x, dict)]}


_FAILED_VIDEO_STATUSES = frozenset(
    {"fail", "failed", "tombstoned", "empty", "rate_limit", "error"}
)


def list_failed_videos_from_db(
    *,
    batch_id: Optional[str] = None,
    limit: int = 500,
    batch_limit: int = 25,
) -> Dict[str, Any]:
    """
    Extract per-video failure rows from stored batch payloads (JSONB).

    Returns ``rows`` plus ``total_fail_in_summaries`` (sum of ``summary.videos_fail``)
    which may exceed ``len(rows)`` when failures were counted in stats but not logged
    per video, or when ``limit`` truncates.
    """
    bid = (batch_id or "").strip() or None
    lim = max(1, min(int(limit), 2000))
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if bid:
                cur.execute(
                    """
                    SELECT COALESCE((summary->>'videos_fail')::int, 0) AS n
                    FROM bronze.youtube_batch_job_runs
                    WHERE batch_id = %s
                    """,
                    (bid,),
                )
            else:
                cur.execute(
                    """
                    SELECT COALESCE(SUM((summary->>'videos_fail')::int), 0)::int AS n
                    FROM (
                        SELECT summary
                        FROM bronze.youtube_batch_job_runs
                        ORDER BY updated_at DESC NULLS LAST
                        LIMIT %s
                    ) recent
                    """,
                    (batch_limit,),
                )
            summary_row = cur.fetchone() or {}
            total_fail = int(summary_row.get("n") or 0)

            cur.execute(
                """
                SELECT
                    b.batch_id,
                    b.step AS batch_step,
                    j.elem->>'state_code' AS state_code,
                    j.elem->>'jurisdiction_id' AS jurisdiction_id,
                    j.elem->>'jurisdiction_name' AS jurisdiction_name,
                    v.elem->>'video_id' AS video_id,
                    v.elem->>'title' AS title,
                    v.elem->>'status' AS status,
                    v.elem->>'error' AS error,
                    v.elem->>'transcript_source' AS transcript_source,
                    v.elem->>'finished_at' AS finished_at,
                    v.elem->>'duration_seconds' AS duration_seconds
                FROM bronze.youtube_batch_job_runs b
                CROSS JOIN LATERAL jsonb_array_elements(
                    CASE
                        WHEN jsonb_typeof(b.payload->'jurisdictions') = 'array'
                        THEN b.payload->'jurisdictions'
                        ELSE '[]'::jsonb
                    END
                ) AS j(elem)
                CROSS JOIN LATERAL jsonb_array_elements(
                    CASE
                        WHEN jsonb_typeof(j.elem->'videos') = 'array'
                        THEN j.elem->'videos'
                        ELSE '[]'::jsonb
                    END
                ) AS v(elem)
                WHERE (%s::text IS NULL OR b.batch_id = %s)
                  AND COALESCE(v.elem->>'video_id', '') <> ''
                  AND (
                    LOWER(COALESCE(v.elem->>'status', '')) = ANY(%s)
                    OR (
                      LOWER(COALESCE(v.elem->>'status', '')) NOT IN (
                        'ok', 'pending', 'skipped', 'noop', ''
                      )
                    )
                  )
                ORDER BY b.updated_at DESC NULLS LAST,
                         v.elem->>'finished_at' DESC NULLS LAST
                LIMIT %s
                """,
                (
                    bid,
                    bid,
                    list(_FAILED_VIDEO_STATUSES),
                    lim + 1,
                ),
            )
            raw_rows = cur.fetchall()
    truncated = len(raw_rows) > lim
    rows_out: List[Dict[str, Any]] = []
    for row in raw_rows[:lim]:
        dur = row.get("duration_seconds")
        try:
            dur_f = float(dur) if dur not in (None, "") else None
        except (TypeError, ValueError):
            dur_f = None
        rows_out.append(
            {
                "batch_id": row["batch_id"],
                "batch_step": row.get("batch_step") or "",
                "state_code": row.get("state_code") or "",
                "jurisdiction_id": row.get("jurisdiction_id") or "",
                "jurisdiction_name": row.get("jurisdiction_name") or "",
                "video": {
                    "video_id": row.get("video_id") or "",
                    "title": row.get("title") or "",
                    "status": row.get("status") or "",
                    "error": row.get("error") or "",
                    "transcript_source": row.get("transcript_source") or "",
                    "finished_at": row.get("finished_at") or "",
                    "duration_seconds": dur_f,
                },
            }
        )
    return {
        "rows": rows_out,
        "total_fail_in_summaries": total_fail,
        "truncated": truncated,
    }


def list_batch_job_meta_from_db(*, limit: int = 30) -> List[Dict[str, Any]]:
    """Lightweight batch rows (no ``payload``) for fast dashboard summary."""
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    batch_id,
                    step,
                    status,
                    started_at,
                    updated_at,
                    finished_at,
                    config,
                    summary
                FROM bronze.youtube_batch_job_runs
                ORDER BY updated_at DESC NULLS LAST
                LIMIT %s
                """,
                (limit,),
            )
            rows = cur.fetchall()
    out: List[Dict[str, Any]] = []
    for row in rows:
        started = row.get("started_at")
        updated = row.get("updated_at")
        finished = row.get("finished_at")
        out.append(
            {
                "batch_id": row["batch_id"],
                "step": row["step"],
                "status": row["status"],
                "started_at": _iso_ts(started),
                "updated_at": _iso_ts(updated),
                "finished_at": _iso_ts(finished),
                "config": row.get("config") or {},
                "summary": row.get("summary") or {},
                "jurisdictions": [],
            }
        )
    return out


def sync_json_batches_to_db(*, limit: int = 100) -> int:
    """Import recent JSON batch files into Postgres (one-time / backfill)."""
    if not _use_db():
        return 0
    jobs = list_batches(limit=limit)
    if not jobs:
        return 0
    with get_db_connection() as conn:
        for job in jobs:
            upsert_batch_job(conn, job)
    return len(jobs)


def enrich_transcript_counts_from_bronze(conn: Any, job: BatchJob) -> None:
    """Set jurisdiction ``bronze_download_rows`` from bronze_event_youtube."""
    jids = [j.jurisdiction_id for j in job.jurisdictions if j.jurisdiction_id]
    if not jids:
        return
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute(
            """
            SELECT
                jurisdiction_id,
                COUNT(*) FILTER (WHERE transcript_download_at IS NOT NULL)::int AS transcripts,
                COUNT(*) FILTER (
                    WHERE transcript_file_error IS NOT NULL
                      AND BTRIM(transcript_file_error) <> ''
                )::int AS transcript_errors
            FROM bronze.bronze_event_youtube
            WHERE jurisdiction_id = ANY(%s)
            GROUP BY jurisdiction_id
            """,
            (jids,),
        )
        by_jid = {r["jurisdiction_id"]: r for r in cur.fetchall()}
    finally:
        cur.close()

    for j in job.jurisdictions:
        row = by_jid.get(j.jurisdiction_id) or {}
        tx = int(row.get("transcripts") or 0)
        j.file_counts = dict(j.file_counts or {})
        j.file_counts["bronze_download_rows"] = tx
        j.file_counts["bronze_transcript_errors"] = int(
            row.get("transcript_errors") or 0
        )


def enrich_transcript_seconds_from_bronze(conn: Any, job: BatchJob) -> None:
    """
    Set ``job.summary['transcript_seconds']`` from ``bronze_event_youtube.duration_minutes``.

    Batch payloads often have per-video stats without ``duration_seconds`` (older runs or
    DB copies). Prefer catalog duration for ok video ids in ``j.videos``; if none, sum
    transcripts downloaded in processed jurisdictions since ``job.started_at``.
    """
    from api.batch_jobs.batch_job_status import (
        transcript_seconds_from_job_videos,
    )

    ok_ids = [
        v.video_id
        for j in job.jurisdictions
        for v in j.videos or []
        if (v.status or "").strip().lower() == "ok" and (v.video_id or "").strip()
    ]
    cur = conn.cursor()
    try:
        if ok_ids:
            cur.execute(
                """
                SELECT COALESCE(SUM(duration_minutes), 0) * 60.0
                FROM bronze.bronze_event_youtube
                WHERE video_id = ANY(%s)
                  AND duration_minutes IS NOT NULL
                  AND duration_minutes > 0
                """,
                (ok_ids,),
            )
            row = cur.fetchone()
            secs = float(row[0] or 0) if row else 0.0
        else:
            active_jids = [
                j.jurisdiction_id
                for j in job.jurisdictions
                if j.jurisdiction_id
                and j.status in ("completed", "failed", "running")
                and (
                    int((j.stats or {}).get("ok") or 0) > 0
                    or any(
                        (v.status or "").strip().lower() == "ok" for v in j.videos or []
                    )
                )
            ]
            if not active_jids:
                secs = transcript_seconds_from_job_videos(job)
            elif job.started_at:
                cur.execute(
                    """
                    SELECT COALESCE(SUM(duration_minutes), 0) * 60.0
                    FROM bronze.bronze_event_youtube
                    WHERE jurisdiction_id = ANY(%s)
                      AND transcript_download_at IS NOT NULL
                      AND transcript_download_at >= %s::timestamptz
                      AND duration_minutes IS NOT NULL
                      AND duration_minutes > 0
                    """,
                    (active_jids, job.started_at),
                )
                row = cur.fetchone()
                secs = float(row[0] or 0) if row else 0.0
            else:
                cur.execute(
                    """
                    SELECT COALESCE(SUM(duration_minutes), 0) * 60.0
                    FROM bronze.bronze_event_youtube
                    WHERE jurisdiction_id = ANY(%s)
                      AND transcript_download_at IS NOT NULL
                      AND duration_minutes IS NOT NULL
                      AND duration_minutes > 0
                    """,
                    (active_jids,),
                )
                row = cur.fetchone()
                secs = float(row[0] or 0) if row else 0.0
    finally:
        cur.close()

    job.summary = dict(job.summary or {})
    job.summary["transcript_seconds"] = round(secs, 1)


def enrich_disk_file_counts(job: BatchJob, *, cache_root: Path | None = None) -> None:
    """Merge on-disk policy cache file counts into each jurisdiction's ``file_counts``."""
    from api.batch_jobs.batch_job_status import (
        count_policy_files_for_jurisdiction,
        policy_disk_file_counts,
    )

    root = cache_root or (
        Path(__file__).resolve().parents[3] / "data" / "cache" / "gemini_transcript_policy"
    )
    for j in job.jurisdictions:
        if not j.jurisdiction_id:
            continue
        scanned = count_policy_files_for_jurisdiction(
            root,
            state_code=j.state_code,
            jurisdiction_id=j.jurisdiction_id,
        )
        j.file_counts = dict(j.file_counts or {})
        j.file_counts.update(policy_disk_file_counts(scanned))


def enrich_jobs_from_bronze(
    jobs: List[BatchJob],
    *,
    only_running_jurisdictions: bool = False,
    enrich_disk: bool = True,
) -> None:
    if not jobs:
        return
    try:
        with get_db_connection() as conn:
            for job in jobs:
                if only_running_jurisdictions:
                    pending = [
                        j
                        for j in job.jurisdictions
                        if j.status in ("running", "pending")
                    ]
                    if not pending:
                        continue
                    stub = BatchJob(
                        batch_id=job.batch_id,
                        step=job.step,
                        jurisdictions=pending,
                    )
                    enrich_transcript_counts_from_bronze(conn, stub)
                    enrich_transcript_seconds_from_bronze(conn, stub)
                    if enrich_disk:
                        enrich_disk_file_counts(stub)
                    by_jid = {j.jurisdiction_id: j for j in pending}
                    for j in job.jurisdictions:
                        if j.jurisdiction_id in by_jid:
                            j.file_counts = dict(j.file_counts or {})
                            j.file_counts.update(by_jid[j.jurisdiction_id].file_counts)
                else:
                    enrich_transcript_counts_from_bronze(conn, job)
                    enrich_transcript_seconds_from_bronze(conn, job)
                    if enrich_disk:
                        enrich_disk_file_counts(job)
    except Exception as exc:
        logger.warning("bronze transcript count enrich failed: %s", exc)


def load_batch_job_from_db(batch_id: str) -> Optional[BatchJob]:
    with get_db_connection() as conn:
        ensure_batch_job_tables(conn)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            try:
                cur.execute(
                    """
                    SELECT y.payload, r.duration_seconds
                    FROM bronze.youtube_batch_job_runs y
                    LEFT JOIN bronze.batch_job_run_youtube u ON u.batch_id = y.batch_id
                    LEFT JOIN bronze.batch_job_run r ON r.id = u.batch_job_run_id
                    WHERE y.batch_id = %s
                    """,
                    (batch_id,),
                )
            except Exception:
                conn.rollback()
                cur.execute(
                    """
                    SELECT payload, NULL::double precision AS duration_seconds
                    FROM bronze.youtube_batch_job_runs
                    WHERE batch_id = %s
                    """,
                    (batch_id,),
                )
            row = cur.fetchone()
    if not row:
        return None
    return _job_from_db_row(row)


def latest_dashboard_revision() -> Optional[str]:
    """Cheap change detector for SSE (max updated_at + running count)."""
    try:
        with get_db_connection() as conn:
            ensure_batch_job_tables(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        COALESCE(MAX(updated_at)::text, ''),
                        COUNT(*) FILTER (WHERE status = 'running')::int
                    FROM bronze.youtube_batch_job_runs
                    """
                )
                updated_at, running = cur.fetchone()
        return f"{updated_at}|{running}"
    except Exception:
        return None
