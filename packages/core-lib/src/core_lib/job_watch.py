"""Alert the admin's phone when a long job stalls, crashes or ends, or a disk is nearly full (#4344).

It also says when a scheduled job still runs an old version after its fix merged (``core_lib.systemd_units``).

``python -m core_lib.job_watch`` is one check; a systemd timer runs it every 15 minutes, so it needs neither the API
nor the Batch jobs page. A job is any process that holds a ``.log`` under ``data/cache`` open for writing, whoever
started it. What the last check saw is kept in ``data/cache/job_watch/state.json``.

Alerts go through ntfy to ``JOB_WATCH_NTFY_TOPIC`` (unset: they are only logged). ntfy is an outside service, so an
alert says which job and what happened, and the last log line stays in the local log.

Each check also asks the local API for the Batch jobs launch status (``GET /api/batch-jobs/launch``), the call that
restarts a launch that died. Before #5051 only the open page made that call, so a run that died at night stayed down
until someone opened the page. ``JOB_WATCH_API_URL`` (default ``http://localhost:8001``) names the API; ``0`` turns
the call off.

How to install, check and stop it: ``web_docs/docs/development/job-alerts.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import time
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from core_lib.paths import repo_root
from core_lib.redact import redact_secrets
from core_lib.systemd_units import (
    Systemctl,
    default_unit_dir,
    find_unit_files,
    outdated_units,
    run_systemctl,
)

LONG_JOB_SECONDS = 3600  # shorter jobs are never reported
QUIET_SECONDS = 3600  # the Batch jobs page calls a job stalled after the same time
BUSY_CPU_SECONDS = 30  # a quiet job that used this much processor time since the last check is still working
DISK_LOW_GB = 10
DISK_OK_GB = 15  # say it is fixed only here, so a disk hovering at the limit sends one alert
DISKS = ("/mnt/c", "/")
# User-local CommunityOne Navigator units that live outside packages/*/systemd/ (#5894).
EXTRA_WATCHED_UNITS = ("discover-watch.service", "discover-lane.service")
_UNSET = object()
_TICKS = os.sysconf("SC_CLK_TCK")
_PREFIX = re.compile(r"^\d{4}-\d\d-\d\d[ T][\d:.,]+\s*\|\s*\w+\s*\|\s*(?:\S+:\S+:\d+\s+-\s+)?")
_ANSI = re.compile(r"\x1b?\[\d*m")
_ADDRESS = re.compile(r"[^\s<>\"',;:()*/]+@[^\s<>\"',;:()/]+")
_URL_LOGIN = re.compile(r"://[^@\s/]+@")


@dataclass
class Job:
    """One log file and the processes writing it."""

    log: str
    started: float  # when its oldest writer started
    cpu: float  # processor seconds used by its writers
    quiet_since: float  # when the log was last written
    stalled: bool = False
    seen: float = 0.0  # the last check that found it running


@dataclass
class News:
    """One change since the last check. ``detail`` comes from a log and never leaves this machine."""

    text: str
    bad: bool = False
    detail: str = ""


@dataclass
class State:
    jobs: dict[str, Job] = field(default_factory=dict)
    low_disks: list[str] = field(default_factory=list)
    old_units: list[str] = field(default_factory=list)  # installed jobs that don't match the merged version
    failed_units: list[str] = field(default_factory=list)  # watched systemd user units in failed state (#5894)


def watched_unit_names(root: Path) -> set[str]:
    """Repo-tracked systemd unit names plus user-local CommunityOne Navigator watcher units."""
    return {p.name for p in find_unit_files(root)} | set(EXTRA_WATCHED_UNITS)


def failed_systemd_units(
    watched: set[str] | None = None,
    *,
    systemctl: Systemctl = run_systemctl,
) -> list[str] | None:
    """Sorted failed systemd user unit names (filtered to ``watched`` when given), or None if unavailable."""
    try:
        rc, output = systemctl(["list-units", "--state=failed", "--plain", "--no-legend", "--no-pager"])
    except OSError as exc:
        logger.warning("Could not query failed systemd user units: {}", exc)
        return None
    if rc != 0:
        logger.warning("systemctl --user list-units --state=failed exited {}", rc)
        return None
    failed = {
        line.split()[0]
        for line in output.splitlines()
        if line.strip()
    }
    if watched is not None:
        failed &= watched
    return sorted(failed)


def running_jobs(root: Path, proc: Path = Path("/proc")) -> dict[str, Job]:
    """Every ``.log`` under ``root`` that a live process holds open for writing, by path."""
    root = root.resolve()
    boot = next(
        float(line.split()[1])
        for line in (proc / "stat").read_text().splitlines()
        if line.startswith("btime")
    )
    found: dict[str, Job] = {}
    for pid_dir in proc.iterdir():
        if not pid_dir.name.isdigit():
            continue
        try:
            logs = set()
            for fd in (pid_dir / "fd").iterdir():
                # One descriptor can close between the listing and the read, often while a process is starting: skip
                # that one, not the whole process (#4423).
                try:
                    target = os.readlink(fd)
                    writing = target.endswith(".log") and fd.lstat().st_mode & 0o200
                except OSError:
                    continue
                if writing and Path(target).is_relative_to(root):
                    logs.add(target)
            if not logs:
                continue
            # The name (field 2) may hold spaces; the rest starts after the last ")". Fields 14 to 17 are the time
            # used by the process and by the children it has waited for; 22 is its start.
            stat = (pid_dir / "stat").read_text().rsplit(")", 1)[1].split()
            cpu = sum(int(v) for v in stat[11:15]) / _TICKS
            started = boot + int(stat[19]) / _TICKS
            for log in logs:
                written = os.stat(log).st_mtime
                job = found.setdefault(log, Job(log, started, 0.0, written))
                job.started = min(job.started, started)
                job.cpu += cpu
        except OSError:  # the process ended, or belongs to another user
            continue
    return found


def exit_status(log: str) -> str | None:
    """The first line the launcher wrote beside the log when the job ended: ``"0"``, another code or ``vanished``.

    None when there is none. A second line, such as ``stopped from this page``, only explains the first.
    """
    path = Path(log).with_suffix(".exit")
    try:
        if path.stat().st_mtime < Path(log).stat().st_mtime - 60:
            return None  # left by an earlier run that used the same log
        return path.read_text(encoding="utf-8").split("\n")[0].strip() or None
    except OSError:
        return None


def last_line(log: str) -> str:
    """The log's last line without its time and module, and without keys, passwords or addresses."""
    try:
        with open(log, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - 8192))
            lines = handle.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    for raw in reversed(lines):
        text = _PREFIX.sub("", _ANSI.sub("", raw)).strip()
        if text:
            text = _URL_LOGIN.sub("://***@", redact_secrets(text))
            return _ADDRESS.sub("[address]", text)[:200]
    return ""


def job_name(log: str) -> str:
    """``data/cache/batch_jobs/launch_discover_20261216_090350.log`` -> ``discover``."""
    stem = Path(log).stem
    launch = re.fullmatch(r"launch_(.+?)_\d{8}_\d{6}", stem)
    return launch[1] if launch else stem


def span(seconds: float) -> str:
    """``5400`` -> ``1 hour 30 minutes``."""
    minutes = max(1, round(seconds / 60))
    hours, rest = divmod(minutes, 60)
    parts = [(hours, "hour"), (rest, "minute")]
    return " ".join(f"{n:,} {word}{'' if n == 1 else 's'}" for n, word in parts if n)


def ran_for(log: str, job: Job) -> float:
    """How long a job that is gone ran: to its last log line, or to the last check that saw it if that is later."""
    try:
        return max(job.seen, os.stat(log).st_mtime) - job.started
    except OSError:
        return job.seen - job.started


def ended(log: str, ran: float) -> News:
    """How a job that is no longer running ended."""
    after, name, code = span(ran), job_name(log), exit_status(log)
    if code == "0":
        return News(f"Finished: {name}, after {after}")
    if code in ("130", "143"):
        return News(f"Stopped by hand: {name}, after {after}")
    if code and code.isdigit():
        return News(f"Failed: {name} ended with error {code}, after {after}", True, last_line(log))
    if code or Path(log).name.startswith("launch_"):  # a launched job always records how it ended
        return News(f"Crashed: {name} stopped without an exit code, after {after}", True, last_line(log))
    return News(f"Ended: {name}, after {after}. It didn't record whether it worked", False, last_line(log))


def compare(
    before: State,
    now_jobs: Mapping[str, Job],
    free_gb: Mapping[str, float],
    now: float,
    old_units: Sequence[str] = (),
    failed_units: Sequence[str] | None = None,
) -> tuple[State, list[News]]:
    """The new state, and what changed since ``before``."""
    after, news = State(), []
    for log, job in now_jobs.items():
        old = before.jobs.get(log)
        quiet = now - job.quiet_since
        # The first check has nothing to compare the processor time with, so it never calls a job stalled.
        idle = old is not None and 0 <= job.cpu - old.cpu < BUSY_CPU_SECONDS
        was_stalled = old is not None and old.stalled
        job.seen = now
        # Only a new log line ends a stall, so a hung job that wakes now and then doesn't alert again and again.
        long_quiet = quiet >= QUIET_SECONDS and now - job.started >= LONG_JOB_SECONDS
        job.stalled = long_quiet and (idle or was_stalled)
        if job.stalled and not was_stalled:
            news.append(News(f"Stalled: {job_name(log)} has done nothing for {span(quiet)}", True, last_line(log)))
        elif was_stalled and not job.stalled:
            news.append(News(f"Moving again: {job_name(log)}"))
        after.jobs[log] = job
    for log, old in before.jobs.items():
        if log not in now_jobs and (ran := ran_for(log, old)) >= LONG_JOB_SECONDS:
            news.append(ended(log, ran))
    for disk, free in free_gb.items():
        was_low = disk in before.low_disks
        if free < (DISK_OK_GB if was_low else DISK_LOW_GB):
            after.low_disks.append(disk)
            if not was_low:
                news.append(News(f"Disk low: {disk_name(disk)} has {free:.0f} GB free", True))
        elif was_low:
            news.append(News(f"Disk fine again: {disk_name(disk)} has {free:.0f} GB free"))
    after.old_units = sorted(old_units)
    for unit in after.old_units:
        if unit not in before.old_units:
            fix = f"python -m core_lib.systemd_units install {unit}"
            news.append(News(f"Old version: {unit} doesn't match the merged one. To update it: {fix}", True))
    news += [News(f"Up to date: {unit}") for unit in before.old_units if unit not in after.old_units]
    if failed_units is None:
        # systemd unreachable: keep prior state so we never emit false recovery alerts.
        after.failed_units = list(before.failed_units)
    else:
        after.failed_units = sorted(set(failed_units))
        for unit in after.failed_units:
            if unit not in before.failed_units:
                news.append(
                    News(f"Failed service: {unit} is in failed state. Check: journalctl --user -u {unit} -n 40", True)
                )
        news += [
            News(f"Recovered: {unit} is no longer failed")
            for unit in before.failed_units
            if unit not in after.failed_units
        ]
    return after, news


def disk_name(mount: str) -> str:
    return "C:" if mount == "/mnt/c" else mount


def free_space() -> dict[str, float]:
    """Free space in GB. Inside WSL the Linux disk's own figure is wrong: it can't grow past what C: has left."""
    return {d: shutil.disk_usage(d).free / 1e9 for d in DISKS if os.path.ismount(d)}


def load_state(path: Path) -> State:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        jobs = {k: Job(**v) for k, v in raw["jobs"].items()}
        return State(
            jobs,
            list(raw["low_disks"]),
            list(raw.get("old_units", [])),
            list(raw.get("failed_units", [])),
        )
    except (OSError, ValueError, KeyError, TypeError):
        return State()


def save_state(path: Path, state: State) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(state), indent=1), encoding="utf-8")
    tmp.replace(path)


def running_list(state: State, now: float) -> str:
    """One line for each long job running now."""
    return "\n".join(
        f"- {job_name(j.log)}: running {span(now - j.started)}, last log line {span(now - j.quiet_since)} ago"
        + (" (stalled)" if j.stalled else "")
        for j in sorted(state.jobs.values(), key=lambda j: j.started)
        if now - j.started >= LONG_JOB_SECONDS
    )


def send_ntfy(title: str, text: str, urgent: bool, env: Mapping[str, str] = os.environ) -> bool:
    """Send one alert. False when no topic is set; raises ``OSError`` when ntfy can't be reached."""
    topic = (env.get("JOB_WATCH_NTFY_TOPIC") or "").strip()
    if not topic:
        return False
    message = {
        "topic": topic,
        "title": title,
        "message": text,
        "priority": 4 if urgent else 3,
        "tags": ["warning" if urgent else "white_check_mark"],
    }
    server = (env.get("JOB_WATCH_NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
    request = urllib.request.Request(  # as JSON, so the topic is in no URL an error or a log could quote
        server, json.dumps(message).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30):
        return True


def check(
    root: Path,
    *,
    dry_run: bool = False,
    send: Callable[[str, str, bool], bool] = send_ntfy,
    jobs: Mapping[str, Job] | None = None,
    free_gb: Mapping[str, float] | None = None,
    old_units: Sequence[str] | None = None,
    failed_units: Any = _UNSET,
    now: float | None = None,
) -> list[News]:
    """One check. The new state is kept only once the alert is out, so a failed send is tried again next time."""
    now = time.time() if now is None else now
    path = root / "job_watch" / "state.json"
    repo = repo_root(__file__)
    state, news = compare(
        load_state(path),
        running_jobs(root) if jobs is None else jobs,
        free_space() if free_gb is None else free_gb,
        now,
        outdated_units(repo, default_unit_dir()) if old_units is None else old_units,
        failed_systemd_units(watched_unit_names(repo)) if failed_units is _UNSET else failed_units,
    )
    news.sort(key=lambda n: not n.bad)
    for item in news:
        logger.log("WARNING" if item.bad else "INFO", "{}{}", item.text, f" | {item.detail}" if item.detail else "")
    if dry_run:
        logger.info("dry run, nothing sent or saved. Long jobs running now:\n{}", running_list(state, now) or "none")
        return news
    if news:
        bad = any(n.bad for n in news)
        title = "Job needs a look" if bad else "Job update"
        if not send(title, "\n".join(n.text for n in news), bad):
            logger.warning("JOB_WATCH_NTFY_TOPIC is not set: logged only")
    save_state(path, state)
    return news


DEFAULT_API_URL = "http://localhost:8001"
RESUME_TIMEOUT_SECONDS = 30


def poke_auto_resume(api_url: str | None = None, *, opener: Callable[..., object] | None = None) -> bool:
    """Ask the local API for the launch status, which restarts dead launches (#5051). True when it answered.

    The API answers from its own state; nothing is sent outside this machine. A down API is logged, not raised.
    """
    base = (api_url if api_url is not None else os.getenv("JOB_WATCH_API_URL", DEFAULT_API_URL)).strip()
    if not base or base == "0":
        return False
    url = base.rstrip("/") + "/api/batch-jobs/launch"
    try:
        with (opener or urllib.request.urlopen)(url, timeout=RESUME_TIMEOUT_SECONDS) as resp:  # type: ignore[operator]
            body = json.loads(resp.read().decode("utf-8") or "{}")
    except (OSError, ValueError) as exc:
        logger.warning("launch status not reached ({}); dead launches are not restarted this check", type(exc).__name__)
        return False
    if not isinstance(body, dict):
        logger.warning("launch status answered with no object; dead launches are not restarted this check")
        return False
    resumed = [str(s) for s in (body.get("resumed_steps") or [])]
    if resumed:
        logger.info("auto-resumed: {}", ", ".join(resumed))
    note = str(body.get("auto_resume_note") or "")
    if note:
        logger.info("auto-resume: {}", note)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print what would be sent; send and save nothing")
    parser.add_argument("--test", action="store_true", help="send the list of long jobs running now")
    parser.add_argument("--root", type=Path, default=repo_root(__file__) / "data" / "cache")
    args = parser.parse_args(argv)
    try:
        if args.test:
            text = running_list(State(running_jobs(args.root)), time.time()) or "No long job is running."
            if not send_ntfy("Job alerts are on", text, False):
                logger.error("JOB_WATCH_NTFY_TOPIC is not set")
                return 1
            logger.success("test alert sent")
        else:
            check(args.root, dry_run=args.dry_run)
            if not args.dry_run:
                # After the alerts, so a slow API never holds them up.
                poke_auto_resume()
    except OSError as exc:  # its text can quote an address, so only its kind is logged
        logger.error("job watch failed: {}", type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
