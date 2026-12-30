"""Discover's pace and ETA on the batch-jobs page (#4593), the way the transcripts row has one.

A place counts as searched once its search finished (``channel_checked_at``, the stamp the progress bar's "not
searched yet" count reads). The pace is how many places were searched in the last 24 hours, under any Filter, and the
ETA is the places not searched yet at that pace. Until #5149 the pace counted only the Filter's own places, so it fell
as its list emptied: 4 cities left read as 16 hours. The YouTube API allows only so many searches a day, so the window
is a whole day: one quota allowance, not the burst of the first hour after midnight. With today's searches used up, the
ETA is never sooner than midnight Pacific, when they resume.

With fewer than ``MIN_PACE_PLACES`` in the window there is no ETA: the row shows "—" and says why, never a made-up time.

The log helpers read only the tail the route already holds (``_tail_lines``), never the whole log.
"""

from __future__ import annotations

import itertools
import re
import statistics
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

SEARCHES_RESUME_NOTE = "Today's YouTube searches are used up; searches resume after midnight Pacific."


# Fewer checks than this in a day is a list running dry or a run just started, not a pace (#5149).
MIN_PACE_PLACES = 20
# YouTube allows our approved project 2,100 searches a day until 2027-06-30, when it has to be renewed (#2858).
# VidNavigator's monthly credits can add thousands in one day (4,721 places on 2026-12-23) and then run out, so the
# pace never counts on more than the daily allowance (#5149).
DAILY_SEARCHES = 2100


def hours_until_searches_resume(now: datetime | None = None) -> float:
    """Hours to the next midnight Pacific, when YouTube's daily searches reset."""
    here = (now or datetime.now(UTC)).astimezone(ZoneInfo("America/Los_Angeles"))
    midnight = (here + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight.astimezone(UTC) - here.astimezone(UTC)).total_seconds() / 3600.0


def _eta_hours(left: int, per_24h: int, not_before: float = 0.0) -> float | None:
    """Hours for ``left`` places at ``per_24h`` a day, never sooner than ``not_before``; None with too few to go on."""
    if left <= 0:
        return 0.0
    if per_24h < MIN_PACE_PLACES:
        return None
    return round(max(left / (per_24h / 24.0), not_before), 1)


def discover_eta(places_left: int, searched_24h: int, quota_out: bool, resume_in: float = 0.0) -> dict[str, Any]:
    """``rate_per_hour``, ``eta_hours``, ``eta_basis`` and ``eta_note`` for one Discover row.

    ``places_left`` is the row's ``not_searched``. ``searched_24h`` is the pace over every place, not only the
    Filter's (#5149). ``eta_basis`` is ``last_24h``, ``done`` (nothing left) or empty (no pace to go on). While
    today's searches are used up (``quota_out``), the ETA is never sooner than ``resume_in`` hours.
    """
    left = max(0, int(places_left or 0))
    day = max(0, int(searched_24h or 0))
    resume = (" " + SEARCHES_RESUME_NOTE) if quota_out else ""
    if left == 0:
        return {"rate_per_hour": None, "eta_hours": 0.0, "eta_basis": "done", "eta_note": "Every place is searched."}
    rate = round(day / 24.0, 2)
    eta = _eta_hours(left, day, resume_in if quota_out else 0.0)
    if eta is None:
        why = "No place" if day == 0 else f"Only {day}"
        return {
            "rate_per_hour": rate,
            "eta_hours": None,
            "eta_basis": "",
            "eta_note": f"{why} searched in the last 24 hours, so no ETA." + resume,
        }
    return {
        "rate_per_hour": rate,
        "eta_hours": eta,
        "eta_basis": "last_24h",
        "eta_note": f"At the last 24 hours' rate ({day:,} places)." + resume,
    }


def apply_discover_eta(payload: dict[str, Any], quota_out: bool) -> dict[str, Any]:
    """Fill the ETA fields on every Discover row of ``payload['stage_report']`` in place; returns ``payload``."""
    report = payload.get("stage_report") if isinstance(payload, dict) else None
    resume_in = hours_until_searches_resume() if quota_out else 0.0
    for row in (report or {}).get("rows") or []:
        if not isinstance(row, dict) or row.get("stage") != "discover":
            continue
        # A report saved before #5149 has only its own Filter's counts.
        searched = int(row.get("pace_search_24h", row.get("searched_24h")) or 0)
        sites = int(row.get("pace_site_24h", row.get("site_checked_24h")) or 0)
        capped = searched > DAILY_SEARCHES and "pace_search_24h" in row
        searched = min(searched, DAILY_SEARCHES) if capped else searched
        eta = discover_eta(int(row.get("not_searched") or 0), searched, quota_out, resume_in)
        if capped and eta["eta_basis"] == "last_24h":
            resume = (" " + SEARCHES_RESUME_NOTE) if quota_out else ""
            eta["eta_note"] = f"At the {DAILY_SEARCHES:,} YouTube searches a day our keys allow." + resume
        # #4686: separate estimates for free checks left and places waiting only for a YouTube search.
        total = max(0, int(row.get("total") or 0))
        site_checked = max(0, int(row.get("site_checked") or 0))
        waiting = max(0, int(row.get("waiting_for_search") or 0))
        site_left = max(0, total - site_checked)
        eta["site_eta_hours"] = _eta_hours(site_left, sites)
        eta["search_eta_hours"] = _eta_hours(waiting, searched, resume_in)
        # The run works by size across every state (#5149), so a state's ETA holds only if the run is on that state.
        if row.get("scope") not in (None, "", "ALL") and eta["eta_hours"]:
            eta["eta_note"] += " Assumes the run is working on this state."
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
