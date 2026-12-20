"""Morning update sent to the owner through ntfy, with a local frontend screenshot (#4904).

Modeled on Research Forge (``healthtransformationlab/gemma-developer-agent``, ``analysis/daily_brief.py``).
Summarizes the last 24 hours of small-batch city loads, nightly topic runs, and stalled/low-disk alerts from
local state files (no database write, no LLM call, never starts a job).

    python -m core_lib.notify.daily_brief
    python -m core_lib.notify.daily_brief --dry-run
    python -m core_lib.notify.daily_brief --no-screenshot
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from loguru import logger

from core_lib import job_watch
from core_lib.notify import ntfy
from core_lib.notify.screenshot import (
    DEFAULT_BASE_URL,
    capture_frontend_screenshot,
    upload_screenshot_to_drive,
)
from core_lib.paths import repo_root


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


def _topic_nightly_line(cache_root: Path, since: datetime) -> str:
    rows = _read_recent_jsonl(cache_root / "topic_nightly" / "runs.jsonl", since=since)
    if not rows:
        return "Topic nightly (24h): no run recorded."
    last = rows[-1]
    status = last.get("status") or "unknown"
    return f"Topic nightly (24h): last run {status}."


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


def build_message(cache_root: Path, *, now: datetime | None = None) -> str:
    """Build the plain-language morning brief body."""
    now = now or datetime.now(UTC)
    since = now - timedelta(hours=24)
    city_line = _city_batch_line(cache_root, since)
    topic_line = _topic_nightly_line(cache_root, since)
    jobs_line = _jobs_line(cache_root)

    batch_rows = _read_recent_jsonl(cache_root / "city_batch_load" / "runs.jsonl", since=since)
    ok_batches = sum(1 for r in batch_rows if r.get("status") == "ok")
    if ok_batches:
        meaning = f"{ok_batches} small-batch city load{'s' if ok_batches != 1 else ''} updated the local site in the last 24 hours."
    else:
        meaning = "No small-batch city loads ran in the last 24 hours."

    detail = " ".join([city_line, topic_line, jobs_line, f"Sent at {ntfy.central_time(now)}."])
    return ntfy.plain_body(meaning, detail=detail, need="nothing")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the brief without sending")
    parser.add_argument("--no-screenshot", action="store_true", help="skip capturing the local frontend")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--root", type=Path, default=repo_root(__file__) / "data" / "cache")
    args = parser.parse_args(argv)

    message = build_message(args.root)
    screenshot = None
    drive_url = None
    if not args.no_screenshot:
        screenshot = capture_frontend_screenshot(
            "/",
            base_url=args.base_url,
            out_dir=args.root / "ntfy_screenshots",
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
                + [f"Screenshot (private Drive): {drive_url}"]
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
