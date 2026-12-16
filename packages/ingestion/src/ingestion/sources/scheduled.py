"""Run the data-source refreshes that are due today on their schedule (#2183). Off by default.

A source names a schedule in ``registry.yaml`` (today only ``monthly_first``: the 1st of each month, UTC). It runs on
it only when its key is listed in ``SOURCES_SCHEDULE_ENABLED`` and launches are on (``SOURCES_ALLOW_LAUNCH=1``), the
same switch the batch-jobs page uses. Each run writes the page's status file, so the page shows it as the last run.

The owner puts one line on this machine's scheduler (nothing here installs it), from the repository root:

    0 6 * * *  cd ~/projects/open-navigator && .venv/bin/python -m ingestion.sources.scheduled --run

Without ``--run`` it only lists what is due and why anything else is skipped. A source already started today is not
started again, so the line can run daily or hourly.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from loguru import logger

from ingestion.sources import run_refresh
from ingestion.sources.registry import Source, load_registry, schedule_enabled_keys

DEFAULT_STATUS_DIR = Path("data") / "cache" / "batch_jobs" / "sources"


@dataclass(frozen=True)
class Decision:
    key: str
    run: bool
    reason: str


def is_due(schedule: str, today: date) -> bool:
    """Whether a schedule falls on ``today``. An empty schedule never does."""
    if schedule == "monthly_first":
        return today.day == 1
    return False


def launch_enabled(env: Mapping[str, str]) -> bool:
    return env.get("SOURCES_ALLOW_LAUNCH", "").strip().lower() in ("1", "true", "yes", "on")


def min_free_gb(env: Mapping[str, str]) -> float:
    try:
        return float(env.get("SOURCES_MIN_FREE_GB", "30"))
    except ValueError:
        return 30.0


def _statuses(status_dir: Path) -> Iterable[dict]:
    if not status_dir.exists():
        return []
    out = []
    for f in sorted(status_dir.glob("src_*.json")):
        try:
            st = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(st, dict):
            out.append(st)
    return out


def _pid_alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def running_key(statuses: Iterable[dict], alive: Callable[[object], bool] = _pid_alive) -> str | None:
    for st in statuses:
        if st.get("state") == "running" and alive(st.get("pid")):
            return str(st.get("key"))
    return None


def started_on(statuses: Iterable[dict], key: str, today: date) -> bool:
    for st in statuses:
        if st.get("key") == key and str(st.get("started_at") or "").startswith(today.isoformat()):
            return True
    return False


def decide(reg: Mapping[str, Source], *, today: date, env: Mapping[str, str], free_gb: float | None,
           statuses: list[dict], alive: Callable[[object], bool] = _pid_alive) -> list[Decision]:
    """One decision per source that has a schedule, in registry order. At most one source runs per call."""
    enabled = schedule_enabled_keys(env)
    busy = running_key(statuses, alive)
    out: list[Decision] = []
    for s in reg.values():
        if not s.schedule:
            continue
        if s.key not in enabled:
            out.append(Decision(s.key, False, "schedule off (not in SOURCES_SCHEDULE_ENABLED)"))
        elif not is_due(s.schedule, today):
            out.append(Decision(s.key, False, f"not due today ({s.schedule})"))
        elif s.cost_class == "billed":
            out.append(Decision(s.key, False, "billed source: never run on a schedule"))
        elif not launch_enabled(env):
            out.append(Decision(s.key, False, "launches are off (set SOURCES_ALLOW_LAUNCH=1)"))
        elif started_on(statuses, s.key, today):
            out.append(Decision(s.key, False, "already started today"))
        elif busy:
            out.append(Decision(s.key, False, f"{busy} refresh already running"))
        elif free_gb is None or free_gb < min_free_gb(env) + s.expected_gb:
            need = min_free_gb(env) + s.expected_gb
            have = "unknown" if free_gb is None else f"{free_gb:.0f} GB"
            out.append(Decision(s.key, False, f"needs {need:.0f} GB free, has {have}"))
        else:
            out.append(Decision(s.key, True, f"due today ({s.schedule})"))
            busy = s.key  # one refresh at a time, as on the page
    return out


def free_gb(path: Path) -> float | None:
    try:
        return shutil.disk_usage(path).free / 1e9
    except OSError:
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true", help="start the refreshes that are due (default: only list them)")
    ap.add_argument("--today", type=date.fromisoformat, default=None, help="YYYY-MM-DD, for a dry check (default: UTC today)")
    ap.add_argument("--status-dir", type=Path, default=DEFAULT_STATUS_DIR)
    ap.add_argument("--free-path", type=Path, default=Path("/mnt/c") if Path("/mnt/c").exists() else Path("."),
                    help="disk to check for free space (default: C: under WSL, else this folder)")
    a = ap.parse_args(argv)
    today = a.today or datetime.now(UTC).date()
    reg = load_registry()
    decisions = decide(reg, today=today, env=os.environ, free_gb=free_gb(a.free_path), statuses=list(_statuses(a.status_dir)))
    if not decisions:
        logger.info("no source has a schedule")
    failed = False
    for d in decisions:
        if not d.run:
            logger.info("{}: skip, {}", d.key, d.reason)
            continue
        if not a.run:
            logger.info("{}: would run, {} (add --run)", d.key, d.reason)
            continue
        src = reg[d.key]
        job_id = f"src_{src.key}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}"
        cmds = [[sys.executable, *c] for c in (src.download_cmd, src.load_cmd) if c]
        logger.info("{}: starting {}", d.key, job_id)
        st = run_refresh.run(cmds, job_id=job_id, key=src.key, status_dir=a.status_dir, dry_run=False)
        if st["state"] == "ok":
            logger.success("{}: {} finished", d.key, job_id)
        else:
            logger.error("{}: {} ended {} (exit {})", d.key, job_id, st["state"], st.get("exit_code"))
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
