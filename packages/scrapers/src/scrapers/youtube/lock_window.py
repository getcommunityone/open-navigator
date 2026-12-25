"""Runtime budget and nightly yield window for shared YouTube lock holders (#5317).

Long-running batch catalog passes (`youtube_run_priority_states_last_n.sh catalog`)
hold ``~/.cache/open-navigator/youtube.lock``. Without a runtime cap or nightly
yield window they can starve the daily 2:15 AM local ``youtube-new-videos.service``
timer (observed Dec 24 & Dec 25, 2026: ``status=75/TEMPFAIL``).

CLI::

    python -m scrapers.youtube.lock_window \\
        --started-epoch <unix-seconds> \\
        [--max-hours 4] \\
        [--yield-window 02:00-05:30]

Exit codes:
- ``0``: keep running.
- ``10``: yield the lock now (prints a plain-language reason to stdout).
- ``2``: invalid arguments.
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime

YIELD_EXIT_CODE = 10
TimeOfDay = tuple[int, int]
YieldWindow = tuple[TimeOfDay, TimeOfDay]

DEFAULT_CATALOG_MAX_HOURS = 4.0
DEFAULT_CATALOG_YIELD_WINDOW = "02:00-05:30"


def _parse_hhmm(value: str) -> TimeOfDay:
    raw = value.strip()
    parts = raw.split(":")
    if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
        raise ValueError(f"Expected HH:MM, got {value!r}")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Time out of range: {value!r}")
    return (hour, minute)


def parse_hhmm_window(spec: str | None) -> YieldWindow | None:
    """Parse ``HH:MM-HH:MM`` into ``((h1, m1), (h2, m2))``, or ``None`` when disabled."""
    raw = (spec or "").strip().lower()
    if raw in {"", "off", "none", "0", "false"}:
        return None
    if "-" not in raw:
        raise ValueError(f"Expected HH:MM-HH:MM or 'off', got {spec!r}")
    start_s, end_s = raw.split("-", 1)
    start = _parse_hhmm(start_s)
    end = _parse_hhmm(end_s)
    if start == end:
        raise ValueError(f"Yield window start and end must differ: {spec!r}")
    return (start, end)


def _in_window(now_local: datetime, window: YieldWindow) -> bool:
    current = (now_local.hour, now_local.minute)
    start, end = window
    if start < end:
        return start <= current < end
    # Overnight window (e.g. 23:30-05:30)
    return current >= start or current < end


def should_yield_youtube_lock(
    started_at: float,
    now: float,
    *,
    max_hours: float | None = None,
    yield_window: YieldWindow | None = None,
    local_now: datetime | None = None,
) -> tuple[bool, str]:
    """Return ``(True, reason)`` when a long-running crawler should yield ``youtube.lock``."""
    elapsed = max(0.0, now - started_at)
    if max_hours is not None and max_hours > 0 and elapsed >= max_hours * 3600.0:
        return (
            True,
            f"Reached MAX_HOURS={max_hours:g} (elapsed {elapsed / 3600.0:.2f}h); yielding youtube.lock.",
        )
    if yield_window is not None:
        dt = local_now if local_now is not None else datetime.fromtimestamp(now).astimezone()
        if _in_window(dt, yield_window):
            (sh, sm), (eh, em) = yield_window
            return (
                True,
                (
                    f"Entered nightly yield window {sh:02d}:{sm:02d}-{eh:02d}:{em:02d} "
                    f"(local time {dt.strftime('%H:%M')}); yielding youtube.lock for daily YouTube pass."
                ),
            )
    return (False, "")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check whether a YouTube batch job should yield youtube.lock."
    )
    parser.add_argument("--started-epoch", type=float, required=True)
    parser.add_argument("--now-epoch", type=float, default=None)
    parser.add_argument("--max-hours", type=str, default="")
    parser.add_argument("--yield-window", type=str, default="")
    args = parser.parse_args(argv)

    max_hours_raw = args.max_hours.strip().lower()
    max_hours: float | None
    if max_hours_raw in {"", "off", "none", "0", "false"}:
        max_hours = None
    else:
        try:
            max_hours = float(max_hours_raw)
        except ValueError:
            print(f"Invalid --max-hours: {args.max_hours!r}", file=sys.stderr)
            return 2
        if max_hours < 0:
            print(f"--max-hours must be >= 0: {args.max_hours!r}", file=sys.stderr)
            return 2

    try:
        window = parse_hhmm_window(args.yield_window)
    except ValueError as exc:
        print(f"Invalid --yield-window: {exc}", file=sys.stderr)
        return 2

    now = time.time() if args.now_epoch is None else args.now_epoch
    should_yield, reason = should_yield_youtube_lock(
        args.started_epoch,
        now,
        max_hours=max_hours,
        yield_window=window,
    )
    if should_yield:
        print(reason)
        return YIELD_EXIT_CODE
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
