"""Morning/hourly update sent to the owner through ntfy, with a status card image (#4904, #5381).

Modeled on Research Forge (``healthtransformationlab/gemma-developer-agent``, ``analysis/daily_brief.py``).
Summarizes the last 24 hours of small-batch city loads, nightly topic and local news runs, stalled/low-disk alerts, and the
5-stage pipeline snapshot (read-only API summary + active systemd units) with a mobile-readable PNG status card
(no database write, no LLM call, never starts a job, never captures ``/admin`` routes).

    python -m core_lib.notify.daily_brief
    python -m core_lib.notify.daily_brief --dry-run
    python -m core_lib.notify.daily_brief --no-screenshot
    python -m core_lib.notify.daily_brief --no-pipeline
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from loguru import logger

from core_lib import job_watch
from core_lib.notify import ntfy
from core_lib.notify.screenshot import (
    DEFAULT_BASE_URL,
    capture_frontend_screenshot,
    prune_old_screenshots,
    upload_screenshot_to_drive,
)
from core_lib.paths import repo_root

DEFAULT_API_URL = "http://127.0.0.1:8001"
PIPELINE_STAGES: tuple[tuple[str, str, str | None], ...] = (
    ("discover", "1 · Discover", "discover-watch.service"),
    ("videos", "2 · Videos", None),
    ("transcripts", "3 · Transcripts", "openpublica-nightly.service"),
    ("transcripts_diarized", "4 · Speakers", "gemini-free-daily.service"),
    ("analyses_light", "5 · Analysis light", None),
)
_SHORT_STAGE_LABELS: dict[str, str] = {
    "discover": "Discover",
    "videos": "Videos",
    "transcripts": "Transcripts",
    "transcripts_diarized": "Speakers",
    "analyses_light": "Analysis",
}
# The least each stage should produce in 24 hours, about half or less of an ordinary day in December 2026: 2,250 places
# searched, 700 to 1,800 videos, 1,000 to 2,150 transcripts and 150 speaker-labelled meetings (#5666). Fixed numbers, not
# an average of the last days: after a week of failure the average is low too.
MIN_24H: dict[str, tuple[str, str, int]] = {
    "discover": ("places searched", "pace_search_24h", 1500),
    "videos": ("new videos", "added_24h", 100),
    "transcripts": ("new transcripts", "added_24h", 500),
    "transcripts_diarized": ("meetings with speakers labelled by Gemini", "added_24h", 50),
}
_URGENT_STAMP = "ntfy_brief/too_low_urgent_on.txt"
URGENT_FROM_HOUR = 7  # Central; the brief can run every hour, and nobody should be woken for this
_DEFAULT_UNITS: tuple[str, ...] = (
    "discover-watch.service",
    "openpublica-nightly.service",
    "gemini-free-daily.service",
    "topic-nightly.service",
    "news-nightly.service",
    "archive-meetings-nightly.service",
    "platform-nightly.service",
    "officials-nightly.service",
)
#: The local news job runs once a night (#5673): with no good run for this long, a night was missed or failed.
NEWS_OVERDUE_HOURS = 26
PLATFORMS_OVERDUE_HOURS = 26
OFFICIALS_OVERDUE_HOURS = 26
#: The meeting platforms as a reader knows them (#5725).
_PLATFORM_NAMES: dict[str, str] = {
    "boardbook": "BoardBook", "civicclerk": "CivicClerk", "civicplus_agenda_center": "CivicPlus", "civicweb": "CivicWeb",
    "eboard": "eBoard", "escribe": "eScribe", "granicus": "Granicus", "iqm2": "IQM2", "legistar": "Legistar",
    "municode_meetings": "Municode Meetings", "powerdms": "PowerDMS", "primegov": "PrimeGov", "swagit": "Swagit",
    "vimeo": "Vimeo",
}
_FONT_BOLD_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_FONT_REGULAR_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _read_recent_jsonl(path: Path, *, since: datetime) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        stamp_raw = item.get("finished_at") or item.get("started_at") or ""
        if not stamp_raw:
            continue
        try:
            stamp = datetime.fromisoformat(str(stamp_raw))
        except ValueError:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=UTC)
        if stamp >= since:
            rows.append(item)
    return rows


def fetch_pipeline_snapshot(
    api_url: str = DEFAULT_API_URL, *, timeout: float = 15.0
) -> dict | None:
    """Fetch the read-only ALL-scope 5-stage summary from the local API. Returns ``None`` if unreachable."""
    url = f"{api_url.rstrip('/')}/api/batch-jobs?cohort=all&detail=summary"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        rows = (payload.get("stage_report") or {}).get("rows") or []
        stages: dict[str, dict] = {}
        for row in rows:
            if isinstance(row, dict) and row.get("scope") == "ALL" and row.get("stage"):
                stages[str(row["stage"])] = row
        if not stages:
            return None
        return {"generated_at": payload.get("generated_at"), "stages": stages}
    except (OSError, urllib.error.URLError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Pipeline snapshot fetch failed for {}: {}", url, type(exc).__name__)
        return None


def active_pipeline_units(units: tuple[str, ...] = _DEFAULT_UNITS) -> set[str]:
    """Return the subset of ``units`` currently ``active`` or ``activating`` under systemd --user."""
    if not units:
        return set()
    try:
        proc = subprocess.run(
            ["systemctl", "--user", "is-active", *units],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        lines = (proc.stdout or "").splitlines()
        return {
            unit
            for unit, state in zip(units, lines, strict=False)
            if state.strip() in {"active", "activating"}
        }
    except (OSError, subprocess.SubprocessError):
        return set()


def _fmt_count(value: float | None) -> str:
    if value is None:
        return "—"
    n = round(float(value))
    if abs(n) >= 100_000:
        return f"{n / 1000:.0f}k"
    if abs(n) >= 10_000:
        return f"{n / 1000:.1f}k"
    return f"{n:,}"


def _parse_iso(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


def _age_hours(raw: str | None, now: datetime) -> float | None:
    dt = _parse_iso(raw)
    if dt is None:
        return None
    return max(0.0, (now - dt).total_seconds() / 3600.0)


def _fmt_age(raw: str | None, now: datetime) -> str:
    hours = _age_hours(raw, now)
    if hours is None:
        return "no output"
    minutes = hours * 60.0
    if minutes < 2:
        return "just now"
    if minutes < 60:
        return f"{round(minutes)}m ago"
    if hours < 48:
        return f"{round(hours)}h ago"
    return f"{round(hours / 24.0)}d ago"


def _stage_delta(stage_key: str, row: dict) -> int | None:
    raw = row.get("discover_found_24h") if stage_key == "discover" else row.get("added_24h")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _watched(stage_key: str, row: dict, field: str) -> int | None:
    """The part of a stage's daily count that its nightly job makes, so another source can't hide that it stopped (#5706).

    Speakers: Gemini's own line. Transcripts: all but archive.org's, which come in by the thousand while that fetch runs.
    """
    made = row.get(field)
    if stage_key == "transcripts_diarized" and row.get("sources"):
        made = next((s.get("added_24h") for s in row["sources"] if s.get("key") == "gemini"), None)
    if stage_key == "transcripts" and made is not None:
        made = int(made) - sum(
            int(b.get("added_24h") or 0) for b in row.get("breakdown") or [] if b.get("entity") == "internet_archive"
        )
    return None if made is None else int(made)


def _pipeline_line(
    pipeline: dict | None,
    *,
    now: datetime,
    active_units: set[str] | None = None,
) -> str:
    stages = (pipeline or {}).get("stages") or {}
    if not stages:
        return ""
    active = active_units or set()
    parts: list[str] = []
    for key, _label, unit in PIPELINE_STAGES:
        row = stages.get(key)
        if not row:
            continue
        name = _SHORT_STAGE_LABELS[key]
        done = row.get("done")
        total = row.get("total")
        if key == "videos" or not total:
            count_text = _fmt_count(done)
        else:
            count_text = f"{_fmt_count(done)}/{_fmt_count(total)}"
        delta = _stage_delta(key, row)
        age = _fmt_age(row.get("last_at"), now)
        notes: list[str] = []
        if delta is not None and delta > 0:
            notes.append(f"+{_fmt_count(delta)}")
        if unit and unit in active:
            notes.append("running")
        if age != "no output" and not (unit and unit in active and age == "just now"):
            notes.append(age)
        note_text = f" ({', '.join(notes)})" if notes else ""
        parts.append(f"{name} {count_text}{note_text}")
    if not parts:
        return ""
    return "Pipeline: " + " · ".join(parts) + "."


def too_low(pipeline: dict | None) -> list[str]:
    """Stages that produced less than ``MIN_24H`` in the last day: a job can end with "success" and still do nothing.

    A stage the API gave no number for is left out, and so is Discover once no place is left to search.
    """
    stages = (pipeline or {}).get("stages") or {}
    low: list[str] = []
    for key, (words, field, least) in MIN_24H.items():
        row = stages.get(key) or {}
        made = _watched(key, row, field)
        if made is None or (key == "discover" and not row.get("not_searched")):
            continue
        if made < least:
            low.append(f"{made:,} {words} in 24 hours, expected {least:,} or more")
    return low


def urgent_is_due(cache_root: Path, now: datetime) -> bool:
    """True once a day, from ``URGENT_FROM_HOUR`` Central: the first brief that finds a stage too low is loud."""
    here = now.astimezone(ZoneInfo("America/Chicago"))
    try:
        last = (cache_root / _URGENT_STAMP).read_text(encoding="utf-8").strip()
    except OSError:
        last = ""
    return here.hour >= URGENT_FROM_HOUR and last != here.date().isoformat()


def note_urgent_sent(cache_root: Path, now: datetime) -> None:
    path = cache_root / _URGENT_STAMP
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(now.astimezone(ZoneInfo("America/Chicago")).date().isoformat(), encoding="utf-8")


def _pipeline_meaning(pipeline: dict) -> str:
    stages = pipeline.get("stages") or {}
    deltas: list[str] = []
    for key, _label, _unit in PIPELINE_STAGES:
        row = stages.get(key)
        if not row:
            continue
        delta = _stage_delta(key, row)
        if delta is not None and delta > 0:
            deltas.append(f"{_SHORT_STAGE_LABELS[key]} +{_fmt_count(delta)}")
    if deltas:
        return "Pipeline 24h: " + ", ".join(deltas) + "."
    return "Pipeline snapshot updated."


def _city_batch_line(cache_root: Path, since: datetime) -> str:
    rows = _read_recent_jsonl(cache_root / "city_batch_load" / "runs.jsonl", since=since)
    if not rows:
        return "City batches (24h): none ran yet."
    ok = sum(1 for r in rows if r.get("status") == "ok")
    failed = len(rows) - ok
    cities: list[str] = []
    for r in rows:
        for city in r.get("cities") or []:
            if city not in cities:
                cities.append(str(city))
    preview = ", ".join(cities[:5])
    if len(cities) > 5:
        preview += f" (+{len(cities) - 5} more)"
    status_part = f"{ok} ok" + (f", {failed} failed" if failed else "")
    city_part = f" ({preview})" if preview else ""
    return f"City batches (24h): {len(rows)} run{'s' if len(rows) != 1 else ''}, {status_part}{city_part}."


def _topic_nightly_line(
    cache_root: Path,
    since: datetime,
    *,
    active_units: set[str] | None = None,
) -> str:
    rows = _read_recent_jsonl(cache_root / "topic_nightly" / "runs.jsonl", since=since)
    last_status = str(rows[-1].get("status") or "unknown") if rows else ""
    if active_units and "topic-nightly.service" in active_units:
        if last_status == "failed":
            return "Topic nightly (24h): running now (prev: failed)."
        return "Topic nightly (24h): running now."
    if not rows:
        return "Topic nightly (24h): no run recorded."
    return f"Topic nightly (24h): last run {last_status}."


def _news_runs(cache_root: Path) -> list[dict]:
    return _read_recent_jsonl(cache_root / "news_nightly" / "runs.jsonl", since=datetime.min.replace(tzinfo=UTC))


def news_overdue(cache_root: Path, now: datetime) -> bool:
    """True when the local news job has run, but not well in the last ``NEWS_OVERDUE_HOURS`` (#5673).

    False before its first run line: a job that isn't installed yet is not a missed night.
    """
    rows = _news_runs(cache_root)
    if not rows:
        return False
    good = [r for r in rows if r.get("status") == "ok"]
    age = _age_hours(good[-1].get("finished_at"), now) if good else None
    return age is None or age > NEWS_OVERDUE_HOURS


def _news_line(cache_root: Path, now: datetime, *, active_units: set[str] | None = None) -> str:
    """When the local news job last ran and how many headlines it added (#5673)."""
    rows = _news_runs(cache_root)
    running = bool(active_units and "news-nightly.service" in active_units)
    if not rows:
        return "Local news: running now." if running else "Local news: no run recorded yet."
    last = rows[-1]
    new = (last.get("new_from_feeds") or 0) + (last.get("new_from_archive") or 0)
    status = str(last.get("status") or "unknown")
    how = f" and {status} at the {last.get('failed_step')} step" if status != "ok" else ""
    parts = [f"Local news: last ran {_fmt_age(last.get('finished_at'), now)}{how}, {new:,} new headlines."]
    if running:
        parts.append("Running now.")
    if news_overdue(cache_root, now):
        parts.append(f"No good run in over {NEWS_OVERDUE_HOURS} hours.")
    if last.get("archive_problem"):
        parts.append(f"Internet Archive: {last['archive_problem']}.")
    return " ".join(parts)


def _platform_runs(cache_root: Path) -> list[dict]:
    return _read_recent_jsonl(cache_root / "platform_nightly" / "runs.jsonl", since=datetime.min.replace(tzinfo=UTC))


def platforms_overdue(cache_root: Path, now: datetime) -> bool:
    """True when the meeting sites job has run, but not well in the last ``PLATFORMS_OVERDUE_HOURS`` (#5725).

    False before its first run line: a job that isn't installed yet is not a missed night.
    """
    rows = _platform_runs(cache_root)
    if not rows:
        return False
    good = [r for r in rows if r.get("status") == "ok"]
    age = _age_hours(good[-1].get("finished_at"), now) if good else None
    return age is None or age > PLATFORMS_OVERDUE_HOURS


def _officials_runs(cache_root: Path) -> list[dict]:
    return _read_recent_jsonl(cache_root / "officials_nightly" / "runs.jsonl", since=datetime.min.replace(tzinfo=UTC))


def officials_overdue(cache_root: Path, now: datetime) -> bool:
    """True when the council lists job has run, but not well in the last ``OFFICIALS_OVERDUE_HOURS`` (#6065)."""
    rows = _officials_runs(cache_root)
    if not rows:
        return False
    good = [r for r in rows if r.get("status") == "ok"]
    age = _age_hours(good[-1].get("finished_at"), now) if good else None
    return age is None or age > OFFICIALS_OVERDUE_HOURS


def _officials_line(cache_root: Path, now: datetime, *, active_units: set[str] | None = None) -> str:
    """When council lists were last read and how many (#6065)."""
    rows = _officials_runs(cache_root)
    running = bool(active_units and "officials-nightly.service" in active_units)
    if not rows:
        return "Council lists: running now." if running else "Council lists: no run recorded yet."
    last = rows[-1]
    status = str(last.get("status") or "unknown")
    how = f" and {status} at the {last.get('failed_step')} step" if status != "ok" else ""
    what = "no count of what was read"
    if last.get("places_read") is not None:
        what = f"read {last.get('councils_read') or 0:,} councils on {last['places_read']:,} websites"
    parts = [f"Council lists: last ran {_fmt_age(last.get('finished_at'), now)}{how}, {what}."]
    if last.get("councils_changed"):
        n = last["councils_changed"]
        parts.append(f"{n:,} council{'s' if n != 1 else ''} changed: rebuild the officials tables.")
    if last.get("refused"):
        n = last["refused"]
        parts.append(f"{n:,} website{'s' if n != 1 else ''} refused us.")
    if running:
        parts.append("Running now.")
    if officials_overdue(cache_root, now):
        parts.append(f"No good run in over {OFFICIALS_OVERDUE_HOURS} hours.")
    return " ".join(parts)


def _platform_names(keys: list[str]) -> str:
    return ", ".join(_PLATFORM_NAMES.get(k, k) for k in keys)


def _platform_line(cache_root: Path, now: datetime, *, active_units: set[str] | None = None) -> str:
    """When the meeting sites were last read and what came in (#5725)."""
    rows = _platform_runs(cache_root)
    running = bool(active_units and "platform-nightly.service" in active_units)
    if not rows:
        return "Meeting sites: running now." if running else "Meeting sites: no run recorded yet."
    last = rows[-1]
    status = str(last.get("status") or "unknown")
    how = f" and {status} at the {last.get('failed_step')} step" if status != "ok" else ""
    if last.get("portals_read") is None:
        what = "no count of what was read"
    else:
        what = (
            f"read {last['portals_read']:,} sites: {last.get('agenda_links_new') or 0:,} new agendas, "
            f"{last.get('minutes_links_new') or 0:,} new minutes, {last.get('meetings_new') or 0:,} new meetings"
        )
    parts = [f"Meeting sites: last ran {_fmt_age(last.get('finished_at'), now)}{how}, {what}."]
    if last.get("files_read") is not None:
        parts.append(f"Read {last['files_read']:,} agenda and minutes files.")
    if last.get("portals_refused"):
        n = last["portals_refused"]
        parts.append(f"{n:,} site{'s' if n != 1 else ''} refused us.")
    if last.get("platforms_stopped"):
        parts.append(f"Stopped asking for the night: {_platform_names(last['platforms_stopped'])}.")
    if last.get("platforms_waiting"):
        parts.append(f"Not asked, refused us lately: {_platform_names(last['platforms_waiting'])}.")
    if last.get("portals_left"):
        parts.append(f"{last['portals_left']:,} sites are still due.")
    if running:
        parts.append("Running now.")
    if platforms_overdue(cache_root, now):
        parts.append(f"No good run in over {PLATFORMS_OVERDUE_HOURS} hours.")
    return " ".join(parts)


def _jobs_line(cache_root: Path) -> str:
    state = job_watch.load_state(cache_root / "job_watch" / "state.json")
    stalled = [job_watch.job_name(j.log) for j in state.jobs.values() if j.stalled]
    parts: list[str] = []
    if stalled:
        parts.append(f"stalled: {', '.join(stalled[:3])}")
    if state.low_disks:
        disks = ", ".join(job_watch.disk_name(d) for d in state.low_disks)
        parts.append(f"low disk: {disks}")
    if not parts:
        return "Jobs and disks: no stalled jobs or low disks."
    return "Jobs and disks: " + "; ".join(parts) + "."


def _load_font(image_font, path: str, size: int):
    if Path(path).is_file():
        try:
            return image_font.truetype(path, size=size)
        except OSError:
            pass
    try:
        return image_font.load_default(size=size)
    except TypeError:
        return image_font.load_default()


def _truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def render_pipeline_card(
    snapshot: dict,
    *,
    out_dir: Path,
    topic_line: str,
    jobs_line: str,
    now: datetime,
    active_units: set[str] | None = None,
) -> Path | None:
    """Render a clean mobile-readable PNG status card for the 5 pipeline stages (#5381).

    Contains only aggregate counts, progress bars, 24h deltas, age/running badges, and the
    topic-nightly / jobs-and-disks footer. Zero admin URLs, credentials, or personal data.
    Returns ``None`` if Pillow is unavailable or rendering fails.
    """
    stages = (snapshot or {}).get("stages") or {}
    if not stages:
        return None
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        logger.debug("Pillow not installed; skipping pipeline status card")
        return None

    active = active_units or set()
    width, height = 760, 560
    bg = "#FFFFFF"
    card_bg = "#F8FAFC"
    border = "#E2E8F0"
    ink = "#0F172A"
    muted = "#475569"
    subtle = "#64748B"
    teal = "#0D9488"
    track = "#E2E8F0"
    footer_bg = "#F1F5F9"

    try:
        img = Image.new("RGB", (width, height), bg)
        draw = ImageDraw.Draw(img)

        font_title = _load_font(ImageFont, _FONT_BOLD_PATH, 22)
        font_sub = _load_font(ImageFont, _FONT_REGULAR_PATH, 13)
        font_label = _load_font(ImageFont, _FONT_BOLD_PATH, 15)
        font_count = _load_font(ImageFont, _FONT_BOLD_PATH, 14)
        font_badge = _load_font(ImageFont, _FONT_BOLD_PATH, 12)
        font_meta = _load_font(ImageFont, _FONT_REGULAR_PATH, 12)
        font_foot = _load_font(ImageFont, _FONT_BOLD_PATH, 13)

        # Header
        draw.text((28, 22), "CommunityOne Navigator · Pipeline Status", fill=ink, font=font_title)
        draw.text((28, 52), f"Updated {ntfy.central_time(now)}", fill=subtle, font=font_sub)
        draw.line((28, 80, width - 28, 80), fill=border, width=1)

        y = 96
        row_h = 66
        gap = 10
        for key, label, unit in PIPELINE_STAGES:
            row = stages.get(key) or {}
            is_running = bool(unit and unit in active)
            hours = _age_hours(row.get("last_at"), now)
            age_text = _fmt_age(row.get("last_at"), now)
            delta = _stage_delta(key, row)
            done = int(row["done"]) if row.get("done") is not None else 0
            total = int(row["total"]) if row.get("total") is not None else 0

            draw.rounded_rectangle(
                (28, y, width - 28, y + row_h),
                radius=10,
                fill=card_bg,
                outline=border,
                width=1,
            )

            # Badge styling
            if is_running:
                badge_text, badge_bg, badge_fg = "Running", "#DCFCE7", "#166534"
            elif hours is not None and hours < 24:
                badge_text, badge_bg, badge_fg = "Ran <24h", "#DBEAFE", "#1E40AF"
            elif hours is not None:
                badge_text, badge_bg, badge_fg = f"{age_text}", "#FEF3C7", "#92400E"
            else:
                badge_text, badge_bg, badge_fg = "Idle", "#E2E8F0", "#475569"

            badge_w = max(78, int(draw.textlength(badge_text, font=font_badge)) + 20)
            bx2 = width - 44
            bx1 = bx2 - badge_w
            draw.rounded_rectangle(
                (bx1, y + 10, bx2, y + 31),
                radius=10,
                fill=badge_bg,
            )
            tw = draw.textlength(badge_text, font=font_badge)
            draw.text((bx1 + (badge_w - tw) / 2, y + 13), badge_text, fill=badge_fg, font=font_badge)

            # Label
            draw.text((44, y + 11), label, fill=ink, font=font_label)

            # Primary count right-aligned left of badge
            if key == "videos" or total <= 0:
                pct = 1.0 if done > 0 else 0.0
                count_text = f"{_fmt_count(done)} videos" if key == "videos" else _fmt_count(done)
            else:
                pct = max(0.0, min(1.0, done / total))
                count_text = f"{_fmt_count(done)} / {_fmt_count(total)} ({pct * 100:.1f}%)"
            cw = draw.textlength(count_text, font=font_count)
            draw.text((bx1 - 14 - cw, y + 12), count_text, fill=ink, font=font_count)

            # Progress bar
            bar_x1, bar_y1, bar_x2, bar_y2 = 44, y + 44, 464, y + 52
            draw.rounded_rectangle((bar_x1, bar_y1, bar_x2, bar_y2), radius=4, fill=track)
            if pct > 0:
                fill_w = max(6, int((bar_x2 - bar_x1) * pct))
                draw.rounded_rectangle(
                    (bar_x1, bar_y1, bar_x1 + fill_w, bar_y2),
                    radius=4,
                    fill=teal,
                )

            # Meta line right of bar
            meta_parts: list[str] = []
            if delta is not None:
                prefix = "+" if delta >= 0 else ""
                meta_parts.append(f"{prefix}{_fmt_count(delta)} in 24h")
            meta_parts.append(age_text)
            meta_text = " · ".join(meta_parts)
            mw = draw.textlength(meta_text, font=font_meta)
            draw.text((bx2 - mw, y + 40), meta_text, fill=muted, font=font_meta)

            y += row_h + gap

        # Footer
        fy1 = 480
        draw.rounded_rectangle(
            (28, fy1, width - 28, height - 20),
            radius=10,
            fill=footer_bg,
            outline=border,
            width=1,
        )
        draw.text((44, fy1 + 12), _truncate(topic_line, 86), fill=ink, font=font_foot)
        draw.text((44, fy1 + 34), _truncate(jobs_line, 92), fill=muted, font=font_meta)

        target_dir = Path(out_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = now.strftime("%Y%m%d_%H%M%S")
        out_path = target_dir / f"pipeline-status_{stamp}.png"
        img.save(out_path, format="PNG")
        prune_old_screenshots(target_dir)
        return out_path
    except Exception as exc:  # noqa: BLE001 - image failure must never block ntfy alerts
        logger.warning("Pipeline status card render failed: {}", type(exc).__name__)
        return None


def build_message(
    cache_root: Path,
    *,
    now: datetime | None = None,
    pipeline: dict | None = None,
    active_units: set[str] | None = None,
) -> str:
    """Build the plain-language morning/hourly brief body."""
    now = now or datetime.now(UTC)
    since = now - timedelta(hours=24)
    city_line = _city_batch_line(cache_root, since)
    topic_line = _topic_nightly_line(cache_root, since, active_units=active_units)
    news_line = _news_line(cache_root, now, active_units=active_units)
    platform_line = _platform_line(cache_root, now, active_units=active_units)
    officials_line = _officials_line(cache_root, now, active_units=active_units)
    jobs_line = _jobs_line(cache_root)
    pipeline_line = _pipeline_line(pipeline, now=now, active_units=active_units)

    batch_rows = _read_recent_jsonl(cache_root / "city_batch_load" / "runs.jsonl", since=since)
    ok_batches = sum(1 for r in batch_rows if r.get("status") == "ok")
    if ok_batches:
        meaning = (
            f"{ok_batches} small-batch city load{'s' if ok_batches != 1 else ''} "
            "updated the local site in the last 24 hours."
        )
    elif pipeline_line and pipeline is not None:
        meaning = _pipeline_meaning(pipeline)
    else:
        meaning = "No small-batch city loads ran in the last 24 hours."

    detail_parts: list[str] = []
    need = "nothing"
    low = too_low(pipeline)
    if low:
        detail_parts.append(meaning)
        meaning = "Too low: " + "; ".join(low) + "."
        need = "ask Claude why, and to fix it"
    elif news_overdue(cache_root, now):
        detail_parts.append(meaning)
        meaning = f"Local news: no good run in over {NEWS_OVERDUE_HOURS} hours."
        need = "ask Claude why, and to fix it"
    elif platforms_overdue(cache_root, now):
        detail_parts.append(meaning)
        meaning = f"Meeting sites: no good run in over {PLATFORMS_OVERDUE_HOURS} hours."
        need = "ask Claude why, and to fix it"
    elif officials_overdue(cache_root, now):
        detail_parts.append(meaning)
        meaning = f"Council lists: no good run in over {OFFICIALS_OVERDUE_HOURS} hours."
        need = "ask Claude why, and to fix it"
    if pipeline_line:
        detail_parts.append(pipeline_line)
    if batch_rows or not pipeline_line:
        detail_parts.append(city_line)
    detail_parts.extend([topic_line, news_line, platform_line, officials_line, jobs_line, f"Sent at {ntfy.central_time(now)}."])
    return ntfy.plain_body(meaning, detail=" ".join(detail_parts), need=need)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the brief without sending")
    parser.add_argument("--no-screenshot", action="store_true", help="skip attaching/uploading an image")
    parser.add_argument("--no-pipeline", action="store_true", help="skip local API pipeline summary")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--api-url",
        default=os.environ.get("OPEN_NAVIGATOR_API_URL") or DEFAULT_API_URL,
    )
    parser.add_argument("--root", type=Path, default=repo_root(__file__) / "data" / "cache")
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    since = now - timedelta(hours=24)
    pipeline = None if args.no_pipeline else fetch_pipeline_snapshot(args.api_url)
    active_units = set() if args.no_pipeline else active_pipeline_units()

    message = build_message(args.root, now=now, pipeline=pipeline, active_units=active_units)
    screenshot = None
    image_label = "Screenshot (private Drive)"
    drive_url = None
    if not args.no_screenshot:
        out_dir = args.root / "ntfy_screenshots"
        if pipeline is not None:
            topic_line = _topic_nightly_line(args.root, since, active_units=active_units)
            jobs_line = _jobs_line(args.root)
            screenshot = render_pipeline_card(
                pipeline,
                out_dir=out_dir,
                topic_line=topic_line,
                jobs_line=jobs_line,
                now=now,
                active_units=active_units,
            )
            if screenshot is not None:
                image_label = "Pipeline status card (private Drive)"
        if screenshot is None:
            screenshot = capture_frontend_screenshot(
                "/",
                base_url=args.base_url,
                out_dir=out_dir,
                name="daily-brief",
            )
        if screenshot is not None and not args.dry_run:
            drive_url = upload_screenshot_to_drive(screenshot, env=os.environ)

    if drive_url:
        message = ntfy.plain_body(
            message.splitlines()[0],
            detail=" ".join(
                [
                    line
                    for line in message.splitlines()[1:]
                    if not line.startswith("You need to:")
                ]
                + [f"{image_label}: {drive_url}"]
            ),
            need=ntfy.need_from_body(message),
        )

    if args.dry_run:
        print(message)
        if screenshot is not None:
            print(f"Screenshot: {screenshot}")
        return 0

    attach = screenshot if ntfy.ntfy_token(os.environ) else None
    try:
        low = too_low(pipeline)
        news_missed = news_overdue(args.root, now)
        sites_missed = platforms_overdue(args.root, now)
        if (low or news_missed or sites_missed or officials_overdue(args.root, now)) and urgent_is_due(args.root, now):
            if low:
                title = "Pipeline: too little done"
            elif news_missed:
                title = "Local news: a night was missed"
            elif sites_missed:
                title = "Meeting sites: a night was missed"
            else:
                title = "Council lists: a night was missed"
            sent = ntfy.needs_you(title, message, screenshot=attach, env=os.environ)
            if sent:
                note_urgent_sent(args.root, now)
        else:
            sent = ntfy.daily(message, screenshot=attach, env=os.environ)
        if not sent:
            logger.warning("NTFY_TOPIC / JOB_WATCH_NTFY_TOPIC is not set: logged only")
            print(message)
    except OSError as exc:
        logger.error("daily brief failed: {}", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
