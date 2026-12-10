"""Read-only count of what a batch launch would cover (#2988).

``GET /api/batch-jobs/launch-preview`` calls :func:`launch_preview`. It lists the places the same way the
pipeline script does (``fetch_batch_plan_jurisdictions``) and counts, per place, the videos the step would
pick: the newest ``n`` that fall in the ``days`` window. The window predicate and the analyze filters are the
ones ``backfill_jurisdiction_transcripts.fetch_pending_videos`` and ``llm.gemini.browser_policy_analysis.fetch_videos``
use, so the number on the page is the number the run works on. Nothing is written and nothing leaves the warehouse.
"""
from __future__ import annotations

import os
import time
from collections import defaultdict
from collections.abc import Sequence
from typing import Any

# Steps that read transcripts and analyze them. Every other step counts catalogued videos.
ANALYZE_LIKE_STEPS = frozenset(
    {
        "analyze",
        "analyze-light",
        "reports-light",
        "analyze-full",
        "reports-full",
    }
)

_CACHE: dict[tuple, tuple] = {}
_CACHE_TTL_SECONDS = 60.0


def _catalog_sql(window: bool) -> str:
    """Per place: videos in the catalog (``bronze_event_youtube``), as captions picks them."""
    from llm.gemini.browser_policy_analysis import days_window_sql

    return f"""
        SELECT jurisdiction_id, LEAST(%(n)s, COUNT(*))::int AS videos
        FROM (
            SELECT DISTINCT ON (y.video_url) y.jurisdiction_id, y.video_url
            FROM bronze.bronze_event_youtube y
            WHERE y.jurisdiction_id = ANY(%(ids)s)
              AND y.video_id IS NOT NULL
              AND BTRIM(y.video_url) <> ''
              {"AND " + days_window_sql("y").replace("%s", "%(days)s", 1) if window else ""}
            ORDER BY y.video_url, y.last_updated DESC NULLS LAST
        ) v
        GROUP BY jurisdiction_id
    """


def _analyze_sql(window: bool) -> str:
    """Per place: videos analyze picks (``fetch_videos`` with ``only_has_transcript`` and untyped meetings)."""
    from llm.gemini.browser_policy_analysis import days_window_sql

    return f"""
        SELECT jurisdiction_id, LEAST(%(n)s, COUNT(*))::int AS videos
        FROM (
            SELECT DISTINCT ON (y.video_url) y.jurisdiction_id, y.video_url
            FROM event_youtube_with_jurisdiction y
            LEFT JOIN bronze.bronze_event_youtube_transcript t ON t.video_id = y.video_id
            WHERE y.jurisdiction_id = ANY(%(ids)s)
              AND y.video_url IS NOT NULL
              AND BTRIM(y.video_url) <> ''
              AND t.has_transcript IS TRUE
              AND COALESCE(t.transcript_source, '') NOT LIKE 'excluded:%%'
              AND (
                UPPER(COALESCE(y.meeting_type, '')) NOT IN ('OTHER', 'UNKNOWN', '')
                OR COALESCE(y.title, '') ~* %(title_re)s
              )
              AND NOT EXISTS (
                SELECT 1 FROM bronze.bronze_youtube_channel_classification c
                WHERE c.channel_id = y.channel_id AND c.is_junk IS TRUE
              )
              AND COALESCE(y.datasource, '') <> 'localview'
              {"AND " + days_window_sql("y").replace("%s", "%(days)s", 1) if window else ""}
            ORDER BY y.video_url, y.last_updated DESC NULLS LAST
        ) v
        GROUP BY jurisdiction_id
    """


def count_videos_per_jurisdiction(
    conn: Any,
    jurisdiction_ids: Sequence[str],
    *,
    step: str,
    n: int,
    days: int | None,
) -> dict[str, int]:
    """``{jurisdiction_id: videos}`` the step would pick: at most ``n`` per place, inside the window."""
    if not jurisdiction_ids:
        return {}
    from llm.gemini.browser_policy_analysis import UNTYPED_MEETING_TITLE_RE

    params: dict[str, Any] = {
        "ids": list(jurisdiction_ids),
        "n": int(n),
        "days": int(days) if days else 0,
        "title_re": UNTYPED_MEETING_TITLE_RE,
    }
    window = bool(days)
    analyze = step in ANALYZE_LIKE_STEPS
    sql = _analyze_sql(window) if analyze else _catalog_sql(window)
    data_schema = (os.getenv("API_DB_SCHEMA") or "gold").strip() or "gold"
    search_path = data_schema if data_schema == "public" else f"{data_schema},public"
    with conn.cursor() as cur:
        cur.execute("SET LOCAL search_path TO " + search_path)
        cur.execute(sql, params)
        rows = cur.fetchall()
    return {str(r[0]): int(r[1]) for r in rows}


def launch_preview(
    conn: Any,
    *,
    step: str,
    states: list[str],
    cohort: str,
    n: int,
    days: int | None,
    database_url: str,
) -> dict[str, Any]:
    """``{jurisdictions, videos, by_state}`` for one launch. ``jurisdictions`` are the places that have at
    least one video for the step; ``videos`` is the sum of the per-place counts (each capped at ``n``)."""
    key = (step in ANALYZE_LIKE_STEPS, tuple(states), cohort, int(n), int(days or 0))
    hit = _CACHE.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_TTL_SECONDS:
        return hit[1]

    from api.batch_jobs.batch_job_status import fetch_batch_plan_jurisdictions

    plan = fetch_batch_plan_jurisdictions(
        states,
        round_robin=False,
        database_url=database_url,
        include_homepage_channels=True,
        cohort=cohort,
    )
    counts = count_videos_per_jurisdiction(
        conn, [j.jurisdiction_id for j in plan], step=step, n=n, days=days
    )
    per_state: dict[str, dict[str, int]] = defaultdict(lambda: {"jurisdictions": 0, "videos": 0})
    for j in plan:
        v = counts.get(j.jurisdiction_id, 0)
        if v <= 0:
            continue
        per_state[j.state_code]["jurisdictions"] += 1
        per_state[j.state_code]["videos"] += v
    by_state = [
        {"state_code": s, "jurisdictions": d["jurisdictions"], "videos": d["videos"]}
        for s, d in sorted(per_state.items())
    ]
    out = {
        "jurisdictions": sum(d["jurisdictions"] for d in by_state),
        "videos": sum(d["videos"] for d in by_state),
        "by_state": by_state,
    }
    _CACHE[key] = (time.monotonic(), out)
    return out
