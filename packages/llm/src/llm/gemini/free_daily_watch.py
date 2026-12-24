"""Keep the free Gemini pass running while free quota is left, and say when it isn't working (#5214).

The daily timer starts :mod:`llm.gemini.free_daily` once. On 2026-12-23 a reboot ended that run after three minutes
and nothing started it again, and no one was told that two days had passed without a transcript. A systemd timer runs
this check every 30 minutes (``packages/llm/systemd/gemini-free-watch.*``). It:

* starts ``gemini-free-daily.service`` when it isn't running, a free key has quota left and a meeting is waiting;
* sends one phone alert when no transcript was finished for :data:`QUIET_SECONDS` while quota was left, again after a
  day if it is still so, and one when transcripts come in again.

Turning ``gemini-free-daily.timer`` off turns this off too. It calls no model and uses no quota.

    python -m llm.gemini.free_daily_watch --dry-run
    python -m llm.gemini.free_daily_watch
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from loguru import logger

from llm.gemini import free_daily as fd
from llm.gemini import keys as key_state

SERVICE = "gemini-free-daily.service"
TIMER = "gemini-free-daily.timer"
QUIET_SECONDS = 3 * 3600
REPEAT_SECONDS = 24 * 3600
#: Checks further apart than this mean the machine was off or asleep: the wait is counted from now.
GAP_SECONDS = 3600
RUNNING = ("active", "activating", "deactivating", "reloading")


@dataclass
class Watch:
    """What the last check saw. Times are epoch seconds; 0 means none."""

    checked: float = 0.0
    waiting_since: float = 0.0  # since when every check found quota left and a meeting to read
    alerted: float = 0.0


@dataclass
class Seen:
    """What this check found."""

    timer_on: bool
    running: bool
    free_keys: int
    waiting: int  # meetings still to read
    last_transcript: float


def decide(before: Watch, seen: Seen, now: float) -> tuple[Watch, bool, str | None]:
    """The new state, whether to start the pass, and the alert to send (``"quiet"``, ``"again"`` or ``None``)."""
    after = Watch(checked=now, alerted=before.alerted)
    alert = None
    if before.alerted and seen.last_transcript > before.alerted:
        alert, after.alerted = "again", 0.0
    if not (seen.timer_on and seen.free_keys and seen.waiting):
        return after, False, alert
    unbroken = before.waiting_since and now - before.checked <= GAP_SECONDS
    after.waiting_since = before.waiting_since if unbroken else now
    quiet = now - max(after.waiting_since, seen.last_transcript)
    if quiet >= QUIET_SECONDS and (
        not after.alerted or now - after.alerted >= REPEAT_SECONDS
    ):
        alert, after.alerted = "quiet", now
    return after, not seen.running, alert


def before_daily_start(now: datetime) -> bool:
    """00:00 to 00:30 Pacific: the new day's scores are being made and the daily timer is about to start the pass."""
    local = now.astimezone(key_state.PACIFIC)
    return local.hour == 0 and local.minute < 30


def last_transcript(audio_root: Path) -> float:
    return max(
        (p.stat().st_mtime for p in audio_root.glob("*/transcribe-*.txt")), default=0.0
    )


def systemctl(*args: str) -> str:
    done = subprocess.run(
        ["systemctl", "--user", *args], capture_output=True, text=True, check=False
    )
    return done.stdout.strip()


def load_watch(path: Path) -> Watch:
    try:
        return Watch(**json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return Watch()


def save_watch(path: Path, watch: Watch) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(watch), indent=1), encoding="utf-8")
    tmp.replace(path)


def message(kind: str) -> tuple[str, str]:
    if kind == "again":
        return "Free Gemini reads are working again", "New transcripts are coming in. You need to: nothing."
    return (
        "Free Gemini reads have stalled",
        (
            "No meeting transcript was finished for 3 hours, and free quota is left. The check keeps restarting the "
            "job. If this doesn't clear, check the laptop's internet connection or restart WSL."
        ),
    )


def look(meetings: Path, audio_root: Path) -> Seen:
    try:
        rows = fd.load_meetings(meetings)
    except (OSError, ValueError, TypeError):
        rows = []
    return Seen(
        timer_on=systemctl("is-active", TIMER) == "active",
        running=systemctl("is-active", SERVICE) in RUNNING,
        free_keys=len(fd.select_free_keys()),
        waiting=len(fd.drop_refused(fd.drop_transcribed(rows, audio_root), audio_root)),
        last_transcript=last_transcript(audio_root),
    )


def check(
    path: Path,
    seen: Seen,
    now: float,
    *,
    dry_run: bool = False,
    start: Callable[[], object] = lambda: systemctl("start", "--no-block", SERVICE),
    send: Callable[[str, str, bool], bool] | None = None,
) -> None:
    """One check. If the alert can't be sent, the earlier alert state is kept, so the next check tries again."""
    before = load_watch(path)
    after, want_start, alert = decide(before, seen, now)
    if want_start and before_daily_start(datetime.fromtimestamp(now, key_state.PACIFIC)):
        want_start = False
    logger.info("{} | start: {} | alert: {}", seen, want_start, alert or "none")
    if dry_run:
        return
    if want_start:
        start()
        logger.info("Started {}", SERVICE)
    if alert:
        if send is None:
            from core_lib.job_watch import send_ntfy as send
        title, text = message(alert)
        try:
            if not send(title, text, alert == "quiet"):
                logger.warning("JOB_WATCH_NTFY_TOPIC is not set: logged only")
        except OSError as err:  # its text can quote an address, so only its kind is logged
            logger.warning("Alert not sent ({}); trying again next time", type(err).__name__)
            after.alerted = before.alerted
    save_watch(path, after)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    p.add_argument("--dry-run", action="store_true", help="say what it would do; start, send and save nothing")
    args = p.parse_args(argv)

    from llm.gemini import audio_extract as ae
    from llm.gemini import failures as fail

    fail.load_env()
    root = ae._audio_root()
    folder = root.parent / "gemini_free_daily"
    check(
        folder / "watch.json",
        look(folder / "meetings.json", root),
        datetime.now(key_state.PACIFIC).timestamp(),
        dry_run=args.dry_run,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
