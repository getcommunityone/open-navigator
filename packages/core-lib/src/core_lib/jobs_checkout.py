"""The checkout the scheduled jobs run from: always ``origin/main``, never a branch someone has checked out (#4933).

Every repo systemd unit used to run from ``~/projects/open-navigator`` and its ``.venv``, whose editable installs point
at that checkout's ``packages/``. Sessions switch branches there, so a nightly job ran whatever branch was checked out:
on 2026-12-20 it was ``feat/4900-search-overhaul``, 9 commits behind ``main`` and with edits in progress.

The jobs now run from a second checkout, ``~/projects/open-navigator-jobs`` (``OPEN_NAVIGATOR_JOBS_DIR``):

* a linked worktree of the same repository, detached at ``origin/main`` and locked against worktree clean-ups, with
  ``data/cache/`` left out of its sparse checkout;
* links back to the main checkout for what git doesn't hold: ``.env``, ``data/cache``, ``youtube_cookies.txt`` and dbt's
  ``profiles.yml`` and ``dbt_packages`` (dbt itself is the main checkout's ``.venv_dbt``, found as before by
  ``hosting.dbt_guard.dbt_bin``), so every output lands where it does today;
* a small venv of its own on the same interpreter as the main ``.venv``. Its ``.pth`` puts this checkout's
  ``packages/*/src`` first and then adds the main ``.venv``'s site-packages for the dependencies, so nothing is
  installed twice.

    python -m core_lib.jobs_checkout setup     # once: worktree, links, venv
    python -m core_lib.jobs_checkout update    # each unit's ExecStartPre
    python -m core_lib.jobs_checkout status

``update`` moves the checkout to ``origin/main`` only when no job is running: each unit runs its job under
``flock --shared`` on :data:`LOCK_PATH`, and ``update`` asks for the lock exclusively without waiting. A job that is
running keeps the code it started with (the ``main`` the last update brought, never a branch); the next one updates.
A missing or dirty checkout, a failed fetch or a failed checkout stops the run (exit 1) and sends a job alert, at most
once a day for the same job and reason (:func:`alert`).
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
import venv
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from loguru import logger

JOBS_DIR_ENV = "OPEN_NAVIGATOR_JOBS_DIR"
MAIN_DIR_ENV = "OPEN_NAVIGATOR_MAIN_DIR"
LOCK_PATH = Path.home() / ".cache" / "open-navigator" / "jobs-checkout.lock"
ALERTS_SENT = LOCK_PATH.with_name("jobs-checkout-alerts.json")
#: Most units don't load it, so the alert reads the topic from it itself (``job-alerts.md``).
JOB_WATCH_ENV = Path.home() / ".config" / "open-navigator" / "job-watch.env"
#: Paths in the jobs checkout that point back at the main checkout. Missing sources are skipped.
LINKS = (
    ".env",
    "data/cache",
    "youtube_cookies.txt",
    "dbt_project/profiles.yml",
    "dbt_project/dbt_packages",
)
SPARSE = ("/*", "!/data/cache/")
PTH_NAME = "00_open_navigator_jobs.pth"
LOCK_REASON = "nightly jobs run from here (#4933); remove only with the timers off"

#: Runs a command and returns (exit code, stdout). Injected in tests.
Runner = Callable[[Sequence[str]], tuple[int, str]]


def run(cmd: Sequence[str]) -> tuple[int, str]:
    proc = subprocess.run(list(cmd), capture_output=True, text=True, check=False)
    if proc.returncode != 0 and proc.stderr.strip():
        logger.debug("{}: {}", " ".join(cmd[:4]), proc.stderr.strip().splitlines()[-1])
    return proc.returncode, proc.stdout.strip()


def jobs_dir() -> Path:
    return Path(
        os.environ.get(JOBS_DIR_ENV) or Path.home() / "projects" / "open-navigator-jobs"
    )


def main_dir() -> Path:
    return Path(
        os.environ.get(MAIN_DIR_ENV) or Path.home() / "projects" / "open-navigator"
    )


@dataclass(frozen=True)
class Paths:
    main: Path
    jobs: Path

    @property
    def main_venv(self) -> Path:
        return self.main / ".venv"

    @property
    def jobs_venv(self) -> Path:
        return self.jobs / ".venv"


def site_packages(venv_dir: Path) -> Path:
    found = sorted(venv_dir.glob("lib/python*/site-packages"))
    if not found:
        raise FileNotFoundError(f"no site-packages under {venv_dir}")
    return found[0]


def editable_paths(site: Path, main: Path) -> list[Path]:
    """The main checkout's source folders the main venv imports from (its editable installs' ``.pth`` lines)."""
    out: list[Path] = []
    for pth in sorted(site.glob("*.pth")):
        for line in pth.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith(("#", "import ")):
                continue
            p = Path(line)
            if p.is_absolute() and (p == main or main in p.parents) and p not in out:
                out.append(p)
    return out


def pth_text(src_paths: Sequence[Path], paths: Paths, main_site: Path) -> str:
    """This checkout's source folders first, then the main venv's site-packages (dependencies) after them."""
    mapped = [paths.jobs / p.relative_to(paths.main) for p in src_paths]
    lines = [str(p) for p in mapped if p.exists()]
    lines.append(f"import site; site.addsitedir({str(main_site)!r})")
    return "\n".join(lines) + "\n"


def ensure_links(paths: Paths) -> list[str]:
    made = []
    for rel in LINKS:
        src, dst = paths.main / rel, paths.jobs / rel
        if not src.exists():
            continue
        if dst.is_symlink() and dst.resolve() == src.resolve():
            continue
        if dst.exists() and not dst.is_symlink():
            raise FileExistsError(f"{dst} exists and is not a link; leaving it")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_symlink():
            dst.unlink()
        dst.symlink_to(src)
        made.append(rel)
    return made


def ensure_venv(paths: Paths) -> Path:
    """Create the jobs venv on the main venv's interpreter if needed, and rewrite its ``.pth``."""
    main_site = site_packages(paths.main_venv)
    if not (paths.jobs_venv / "bin" / "python").exists():
        cfg = (paths.main_venv / "pyvenv.cfg").read_text(encoding="utf-8")
        exe = next(
            (
                line.split("=", 1)[1].strip()
                for line in cfg.splitlines()
                if line.startswith("executable")
            ),
            sys.executable,
        )
        rc, _ = run([exe, "-m", "venv", "--without-pip", str(paths.jobs_venv)])
        if rc != 0:
            venv.create(paths.jobs_venv, with_pip=False)
    site = site_packages(paths.jobs_venv)
    (site / PTH_NAME).write_text(
        pth_text(editable_paths(main_site, paths.main), paths, main_site),
        encoding="utf-8",
    )
    return site


def setup(paths: Paths, runner: Runner = run) -> int:
    if not (paths.jobs / ".git").exists():
        steps = [
            ["git", "-C", str(paths.main), "fetch", "-q", "origin", "main"],
            [
                "git",
                "-C",
                str(paths.main),
                "worktree",
                "add",
                "--no-checkout",
                "--detach",
                str(paths.jobs),
                "origin/main",
            ],
            [
                "git",
                "-C",
                str(paths.jobs),
                "sparse-checkout",
                "set",
                "--no-cone",
                *SPARSE,
            ],
            ["git", "-C", str(paths.jobs), "checkout", "--detach", "origin/main"],
            [
                "git",
                "-C",
                str(paths.main),
                "worktree",
                "lock",
                "--reason",
                LOCK_REASON,
                str(paths.jobs),
            ],
        ]
        for cmd in steps:
            rc, _ = runner(cmd)
            if rc != 0:
                logger.error("setup failed at: {}", " ".join(cmd))
                return 1
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    keep_cache_out(paths, runner)
    made = ensure_links(paths)
    ensure_venv(paths)
    logger.success(
        "Jobs checkout ready at {} (links made: {})",
        paths.jobs,
        ", ".join(made) or "none new",
    )
    return 0


def is_clean(paths: Paths, runner: Runner) -> bool:
    rc, out = runner(
        ["git", "-C", str(paths.jobs), "status", "--porcelain", "--untracked-files=no"]
    )
    return rc == 0 and not out


def keep_cache_out(paths: Paths, runner: Runner) -> None:
    """Keep git's eyes off the tracked files under ``data/cache``.

    The sparse checkout leaves them out, and ``data/cache`` is a link to the main checkout's folder. Git sees the
    main copies through the link, drops their skip-worktree mark and then calls them deleted, which would make the
    checkout look edited and stop every job (#4933). ``sparse.expectFilesOutsideOfPatterns`` stops git dropping the
    mark; any entry that already lost it gets it back.
    """
    runner(
        [
            "git",
            "-C",
            str(paths.jobs),
            "config",
            "--worktree",
            "sparse.expectFilesOutsideOfPatterns",
            "true",
        ]
    )
    rc, out = runner(
        ["git", "-C", str(paths.jobs), "ls-files", "-t", "--", "data/cache"]
    )
    lost = [
        line[2:] for line in out.splitlines() if rc == 0 and not line.startswith("S ")
    ]
    if lost:
        runner(
            [
                "git",
                "-C",
                str(paths.jobs),
                "update-index",
                "--skip-worktree",
                "--",
                *lost,
            ]
        )


def env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                out[key.strip().removeprefix("export ").strip()] = value.strip().strip(
                    "'\""
                )
    return out


def alert(
    job: str, problem: str, sent_path: Path = ALERTS_SENT, today: date | None = None
) -> bool:
    """Tell the owner a job didn't run, once a day per job and problem. Returns whether an alert went out."""
    day = (today or date.today()).isoformat()
    key = f"{job}: {problem}"
    try:
        sent = json.loads(sent_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        sent = {}
    if sent.get(key) == day:
        return False
    from core_lib.notify import ntfy

    env = {**env_file(JOB_WATCH_ENV), **os.environ}
    if not ntfy.ntfy_topic(env):
        logger.warning("No ntfy topic set; no alert for: {}", key)
        return False
    ok = ntfy.needs_you(
        f"{job} didn't run",
        f"{job} didn't run: {problem}.\n"
        "You need to: run python -m core_lib.jobs_checkout status, fix the jobs checkout, then start the job again.",
        env=env,
    )
    if ok:
        sent[key] = day
        sent_path.parent.mkdir(parents=True, exist_ok=True)
        sent_path.write_text(json.dumps(sent, indent=1), encoding="utf-8")
    return ok


def update(
    paths: Paths,
    runner: Runner = run,
    lock_path: Path = LOCK_PATH,
    job: str = "",
    notify: Callable[[str, str], object] | None = None,
) -> int:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.info(
                "A job is running from the jobs checkout; staying on {}",
                head(paths, runner),
            )
            return 0
        try:
            problem = _update_locked(paths, runner)
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    if problem is None:
        return 0
    logger.error("{}; not running", problem)
    if job:
        try:
            (notify or alert)(job, problem)
        except (
            OSError,
            ValueError,
        ) as err:  # a courtesy: the exit code still stops the run
            logger.warning("Alert not sent: {}", err)
    return 1


def _update_locked(paths: Paths, runner: Runner) -> str | None:
    """Bring the checkout to ``origin/main``; return what went wrong, or None."""
    if not (paths.jobs / ".git").exists():
        return (
            f"no jobs checkout at {paths.jobs} (python -m core_lib.jobs_checkout setup)"
        )
    keep_cache_out(paths, runner)
    if not is_clean(paths, runner):
        return f"the jobs checkout {paths.jobs} has changes"
    before = head(paths, runner)
    rc, _ = runner(["git", "-C", str(paths.jobs), "fetch", "-q", "origin", "main"])
    if rc != 0:
        return f"git fetch of origin main failed (still at {before})"
    rc, _ = runner(
        ["git", "-C", str(paths.jobs), "checkout", "-q", "--detach", "origin/main"]
    )
    if rc != 0:
        return f"could not check out origin/main in {paths.jobs}"
    ensure_links(paths)
    ensure_venv(paths)
    after = head(paths, runner)
    logger.info(
        "Jobs checkout at {}{}", after, "" if after == before else f" (was {before})"
    )
    return None


def head(paths: Paths, runner: Runner = run) -> str:
    rc, out = runner(["git", "-C", str(paths.jobs), "log", "-1", "--format=%h %cs %s"])
    return out if rc == 0 and out else "unknown"


def status_line(paths: Paths, runner: Runner = run) -> str:
    if not (paths.jobs / ".git").exists():
        return f"Jobs run from {paths.jobs}: not set up (python -m core_lib.jobs_checkout setup)"
    rc, behind = runner(
        ["git", "-C", str(paths.jobs), "rev-list", "--count", "HEAD..origin/main"]
    )
    lag = (
        f", {behind} behind origin/main" if rc == 0 and behind not in ("", "0") else ""
    )
    keep_cache_out(paths, runner)
    dirty = "" if is_clean(paths, runner) else ", HAS CHANGES"
    return f"Jobs run from {paths.jobs} at {head(paths, runner)}{lag}{dirty}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="The checkout the scheduled jobs run from (#4933)"
    )
    p.add_argument("command", choices=("setup", "update", "status"))
    p.add_argument(
        "--job",
        default="",
        help="the unit this update runs for (%%n); a failed update alerts the owner about it",
    )
    args = p.parse_args(argv)
    paths = Paths(main=main_dir(), jobs=jobs_dir())
    if args.command == "setup":
        return setup(paths)
    if args.command == "update":
        return update(paths, job=args.job)
    print(status_line(paths))
    return 0


if __name__ == "__main__":
    sys.exit(main())
