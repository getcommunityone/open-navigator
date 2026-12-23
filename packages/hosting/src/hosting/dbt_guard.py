"""Run dbt with one build at a time on this machine (#3751).

    python -m hosting.dbt_guard -- build --select topic_place_reading
    python -m hosting.dbt_guard --wait-minutes 180 -- build --select tag:serving

Two builds at once block each other on table locks and share one disk, so both crawl. ``build``, ``run``, ``seed`` and
``snapshot`` take a machine-wide lock first; any other dbt command runs straight away.

The lock is an flock on an open file that dbt inherits: this module replaces itself with dbt (``execv``), so signals,
output and the exit code are dbt's own, and Linux drops the lock when the dbt process ends, even if it is killed.
dbt 1.11 closes its ``on-run-start`` connection before the first model, so a lock held in Postgres would be lost.

``DBT_BUILD_GUARD=held`` tells the project's first ``on-run-start`` hook (``require_build_guard``) that the lock is held.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from loguru import logger

LOCKED_COMMANDS = {"build", "run", "seed", "snapshot"}
GUARD_ENV = "DBT_BUILD_GUARD"
EXIT_BUSY = 75  # EX_TEMPFAIL: nothing ran, try again later
_POLL_SECONDS = 5.0
_REPORT_SECONDS = 300.0


def lock_path() -> Path:
    """One lock per machine, not per checkout: every worktree builds into the same warehouse."""
    return Path(os.environ.get("DBT_BUILD_LOCK") or Path.home() / ".cache" / "open-navigator" / "dbt-build.lock")


def dbt_bin(start: Optional[Path] = None) -> str:
    """``DBT_BIN``, else the dbt environment of this checkout, else the main checkout's (worktrees have none), else PATH."""
    explicit = os.environ.get("DBT_BIN", "").strip()
    if explicit:
        return explicit
    here = (start or Path.cwd()).resolve()
    roots = [here, *here.parents]
    found = subprocess.run(
        ["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True, text=True, check=False,
    )
    if found.returncode == 0:
        roots.append(Path(found.stdout.strip()).parent)
    for root in roots:
        for env in (root / "dbt_project" / ".venv_dbt", root / ".venv_dbt", root / ".venv-dbt"):
            if (env / "bin" / "dbt").is_file():
                return str(env / "bin" / "dbt")
    return shutil.which("dbt") or "dbt"


def dbt_command(args: List[str]) -> str:
    """The dbt subcommand: the first argument that names one (global flags may come before it)."""
    return next((a for a in args if a in LOCKED_COMMANDS), "")


def read_holder(fd: int) -> Dict[str, str]:
    try:
        return json.loads(os.pread(fd, 8192, 0).decode() or "{}")
    except ValueError:
        return {}


def describe(holder: Dict[str, str]) -> str:
    if not holder:
        return "another build"
    return f"pid {holder.get('pid')} since {holder.get('since')} in {holder.get('cwd')}: dbt {holder.get('args')}"


def acquire(
    path: Path, args: List[str], wait_seconds: float, sleep: Callable[[float], None] = time.sleep
) -> Optional[int]:
    """The locked file descriptor, inheritable so dbt keeps the lock. ``None`` when the wait ran out."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    deadline = time.monotonic() + wait_seconds
    next_report = 0.0
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            now = time.monotonic()
            if now >= deadline:
                logger.error("Gave up waiting for the dbt build lock. Held by {}", describe(read_holder(fd)))
                os.close(fd)
                return None
            if now >= next_report:
                logger.info("Waiting for the dbt build lock. Held by {}", describe(read_holder(fd)))
                next_report = now + _REPORT_SECONDS
            sleep(min(_POLL_SECONDS, max(0.0, deadline - now)))
    holder = {
        "pid": str(os.getpid()),
        "since": time.strftime("%Y-%m-%d %H:%M:%S"),
        "cwd": os.getcwd(),
        "args": " ".join(args)[:2000],
    }
    os.ftruncate(fd, 0)
    os.pwrite(fd, json.dumps(holder).encode(), 0)
    os.set_inheritable(fd, True)
    return fd


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m hosting.dbt_guard", description="Run dbt, one build at a time.")
    parser.add_argument("--wait-minutes", type=float, default=60.0, help="how long to wait for another build (default 60)")
    parser.add_argument("dbt_args", nargs=argparse.REMAINDER, help="-- then the dbt command, e.g. -- build --select x")
    opts = parser.parse_args(argv)
    args = opts.dbt_args[1:] if opts.dbt_args[:1] == ["--"] else opts.dbt_args
    if not args:
        parser.error("give a dbt command after --, for example: -- build --select topic_question")

    env = dict(os.environ)
    # dbt posts usage statistics after every command. With the network frozen that post never returns, and two nightly
    # runs hung on it (#5106). A build needs only the local database.
    env.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
    if dbt_command(args):
        if acquire(lock_path(), args, opts.wait_minutes * 60) is None:
            return EXIT_BUSY
        env[GUARD_ENV] = "held"
    binary = dbt_bin()
    sys.stdout.flush()
    sys.stderr.flush()
    os.execvpe(binary, [binary, *args], env)
    raise AssertionError("execvpe does not return")


if __name__ == "__main__":
    raise SystemExit(main())
