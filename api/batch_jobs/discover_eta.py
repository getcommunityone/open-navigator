"""Discover's pace and ETA on the batch-jobs page (#4593), the way the transcripts row has one.

A place counts as searched once its search finished (``channel_checked_at``, the stamp the progress bar's "not
searched yet" count reads). The pace is how many places were searched in the last 24 hours, and the ETA is the places
not searched yet at that pace. The YouTube API allows only so many searches a day, so the window is a whole day: one
quota allowance, not the burst of the first hour after midnight.

The window stays the last 24 hours when today's searches are used up; only the note changes, to say searches resume
after midnight Pacific. Today's count since midnight Pacific is not the day's allowance: a run still stamps places
whose own website gives the channel after the quota runs out, and the 24-hour window always holds today's, so today's
count can only understate the pace (2026-12-18 10:58 CST: 131 today against 216 in the last 24 hours).

With no search in the window there is no ETA: the row shows "—" and says why, never a made-up time.

The log helpers read only the tail the route already holds (``_tail_lines``), never the whole log.
"""

from __future__ import annotations

import itertools
import re
import statistics
from datetime import datetime
from typing import Any

SEARCHES_RESUME_NOTE = "Today's YouTube searches are used up; searches resume after midnight Pacific."


def discover_eta(places_left: int, searched_24h: int, quota_out: bool) -> dict[str, Any]:
    """``rate_per_hour``, ``eta_hours``, ``eta_basis`` and ``eta_note`` for one Discover row.

    ``places_left`` is the row's ``not_searched``. ``eta_basis`` is ``last_24h``, ``done`` (nothing left) or empty
    (no pace to go on). ``quota_out`` changes only the note, never the pace.
    """
    left = max(0, int(places_left or 0))
    day = max(0, int(searched_24h or 0))
    resume = (" " + SEARCHES_RESUME_NOTE) if quota_out else ""
    if left == 0:
        return {"rate_per_hour": None, "eta_hours": 0.0, "eta_basis": "done", "eta_note": "Every place is searched."}
    if day == 0:
        return {
            "rate_per_hour": 0.0,
            "eta_hours": None,
            "eta_basis": "",
            "eta_note": "No place searched in the last 24 hours, so no ETA." + resume,
        }
    rate = day / 24.0
    return {
        "rate_per_hour": round(rate, 2),
        "eta_hours": round(left / rate, 1),
        "eta_basis": "last_24h",
        "eta_note": f"At the last 24 hours' rate ({day:,} places)." + resume,
    }


def _eta_hours(left: int, per_24h: int) -> float | None:
    if left <= 0:
        return 0.0
    if per_24h <= 0:
        return None
    return round(left / (per_24h / 24.0), 1)


def apply_discover_eta(payload: dict[str, Any], quota_out: bool) -> dict[str, Any]:
    """Fill the ETA fields on every Discover row of ``payload['stage_report']`` in place; returns ``payload``."""
    report = payload.get("stage_report") if isinstance(payload, dict) else None
    for row in (report or {}).get("rows") or []:
        if not isinstance(row, dict) or row.get("stage") != "discover":
            continue
        eta = discover_eta(int(row.get("not_searched") or 0), int(row.get("searched_24h") or 0), quota_out)
        # #4686: separate estimates for free checks left and places waiting only for a YouTube search.
        total = max(0, int(row.get("total") or 0))
        site_checked = max(0, int(row.get("site_checked") or 0))
        waiting = max(0, int(row.get("waiting_for_search") or 0))
        site_left = max(0, total - site_checked)
        eta["site_eta_hours"] = _eta_hours(site_left, int(row.get("site_checked_24h") or 0))
        eta["search_eta_hours"] = _eta_hours(waiting, int(row.get("searched_24h") or 0))
        # The run works one state at a time, so a state's ETA holds only if the run comes back to it.
        if row.get("scope") not in (None, "", "ALL") and eta["eta_hours"]:
            eta["eta_note"] += " Assumes the run comes back to this state."
        row.update(eta)
    return payload


_LOG_LINE_TS_RE = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d+)?)\s*\|")
_PLACE_START_RE = re.compile(r"Discovering YouTube channels for (.+?)\s*$")
# Gaps of an hour or more are a pause (a restart, a sleeping machine), not a place's time, as in _stage_timing.
_MAX_GAP_SECONDS = 3600.0


def discover_log_pace(lines: list[str]) -> dict[str, Any]:
    """Seconds per place and the last place finished, from a Discover launch log's tail (#4593).

    Each place starts with "Discovering YouTube channels for <name>, <ST>". A place is finished when the next one
    starts, so the last finished place is the one before the newest start, and it finished at that start's time
    (local wall time, as loguru writes it). ``seconds_per_place`` is the median gap between starts, which covers
    every place the run worked through, searched or skipped for quota.
    """
    starts: list[tuple[datetime, str, str]] = []
    for ln in lines:
        m = _PLACE_START_RE.search(ln or "")
        t = _LOG_LINE_TS_RE.match(ln or "")
        if not m or not t:
            continue
        try:
            ts = datetime.fromisoformat(t.group(1))
        except ValueError:
            continue
        starts.append((ts, t.group(1), m.group(1).strip()))
    gaps = [
        g
        for g in ((b[0] - a[0]).total_seconds() for a, b in itertools.pairwise(starts))
        if 0 < g < _MAX_GAP_SECONDS
    ]
    seconds: float | None = round(statistics.median(gaps), 1) if gaps else None
    last_place, last_place_at = "", ""
    if len(starts) >= 2:
        last_place = starts[-2][2][:200]
        last_place_at = starts[-1][1]
    return {"seconds_per_place": seconds, "last_place": last_place, "last_place_at": last_place_at}
