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
    python -m core_lib.jobs_checkout run --job <unit> -- -m <module> [args]   # each unit's ExecStart
    python -m core_lib.jobs_checkout update    # by hand: move the first checkout to origin/main
    python -m core_lib.jobs_checkout status

A running job's files never change under it, and a job that starts while another runs still gets the current ``main``
(#5077). ``run`` fetches ``origin/main`` and takes the first checkout it can use: one no job is running from (it moves
that one to ``origin/main``), or one already there. When a day-long job holds the first checkout on older code, the next
job uses ``open-navigator-jobs-2``, then ``-3``, made the first time they are needed. Each checkout has its own lock,
held shared by every job running from it; ``run`` replaces itself with the job, so the lock ends with the job. If all of
them are held on older code, the job runs on the least old one and a warning says how many commits behind it is.

An update that a restart cut off leaves git's ``index.lock`` behind and the files half changed. The next job puts it right
(:func:`mend`, #5668): the leftovers go into a git stash, nothing is deleted. A checkout with any other change is left
alone, and the owner hears about it once a day (:func:`alert_edited`).

A missing or dirty checkout, a failed fetch or a failed checkout stops the run (exit 1) and sends a job alert, at most
once a day for the same job and reason (:func:`alert`). ``--even-if-stale`` runs on the code already there instead.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
import venv
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import IO

from loguru import logger

JOBS_DIR_ENV = "OPEN_NAVIGATOR_JOBS_DIR"
MAIN_DIR_ENV = "OPEN_NAVIGATOR_MAIN_DIR"
LOCK_PATH = Path.home() / ".cache" / "open-navigator" / "jobs-checkout.lock"
#: Checkouts at most, the first included. Each is about 220 MB of files; git history is shared.
MAX_CHECKOUTS = 3
#: A hung git command would hold up every other job's start.
GIT_TIMEOUT_S = 300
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
    try:
        proc = subprocess.run(
            list(cmd),
            capture_output=True,
            text=True,
            check=False,
            timeout=GIT_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        logger.warning("{}: no answer in {} s", " ".join(cmd[:4]), GIT_TIMEOUT_S)
        return 124, ""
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


def checkout_paths(paths: Paths, n: int) -> Paths:
    """The nth checkout: the first is ``paths.jobs`` itself, the others sit beside it as ``<name>-<n>``."""
    if n == 1:
        return paths
    return Paths(main=paths.main, jobs=paths.jobs.with_name(f"{paths.jobs.name}-{n}"))


def checkout_lock(lock_path: Path, n: int) -> Path:
    return (
        lock_path
        if n == 1
        else lock_path.with_name(f"{lock_path.stem}-{n}{lock_path.suffix}")
    )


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


def is_made(paths: Paths) -> bool:
    """Whether ``setup`` finished: the venv is its last step, so a checkout cut off half way doesn't have it."""
    return (paths.jobs / ".git").exists() and (
        paths.jobs_venv / "bin" / "python"
    ).exists()


def setup(paths: Paths, runner: Runner = run) -> int:
    """Make the checkout, or finish one that was cut off half way."""
    main, jobs = ["git", "-C", str(paths.main)], ["git", "-C", str(paths.jobs)]
    steps: list[list[str]] = []
    if not (paths.jobs / ".git").exists():
        add = ["worktree", "add", "--no-checkout", "--detach"]
        steps += [
            [*main, "fetch", "-q", "origin", "main"],
            [*main, *add, "--lock", "--reason", LOCK_REASON]
            + [str(paths.jobs), "origin/main"],
        ]
    # Git writes the index last, so an empty one means no checkout ever finished here and nobody's edits are at risk.
    if steps or runner([*jobs, "ls-files"]) == (0, ""):
        steps += [
            [*jobs, "sparse-checkout", "set", "--no-cone", *SPARSE],
            [*jobs, "checkout", "-q", "--force", "--detach", "origin/main"],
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


def _send_once_a_day(
    key: str, title: str, body: str, sent_path: Path, today: date | None
) -> bool:
    day = (today or date.today()).isoformat()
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
    ok = ntfy.needs_you(title, body, env=env)
    if ok:
        sent[key] = day
        sent_path.parent.mkdir(parents=True, exist_ok=True)
        sent_path.write_text(json.dumps(sent, indent=1), encoding="utf-8")
    return ok


def alert_edited(
    problem: str, sent_path: Path = ALERTS_SENT, today: date | None = None
) -> bool:
    """Tell the owner a jobs checkout can't be used because of changes in it, once a day whichever job finds it (#5668)."""
    return _send_once_a_day(
        problem,
        "A jobs checkout can't be used",
        f"Scheduled jobs skip one of their checkouts: {problem}.\n"
        "You need to: look at its changes with git status there, then keep or drop them. Jobs use the other checkouts "
        "until then.",
        sent_path,
        today,
    )


def alert(
    job: str, problem: str, sent_path: Path = ALERTS_SENT, today: date | None = None
) -> bool:
    """Tell the owner a job didn't run, once a day per job and problem. Returns whether an alert went out."""
    return _send_once_a_day(
        f"{job}: {problem}",
        f"{job} didn't run",
        f"{job} didn't run: {problem}.\n"
        "You need to: run python -m core_lib.jobs_checkout status, fix the jobs checkout, then start the job again.",
        sent_path,
        today,
    )


def update(
    paths: Paths,
    runner: Runner = run,
    lock_path: Path = LOCK_PATH,
    job: str = "",
    notify: Callable[[str, str], object] | None = None,
) -> int:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with picking(lock_path), open(lock_path, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            logger.warning(
                "A job is running from {}; staying on {}, {} commits behind origin/main",
                paths.jobs,
                head(paths, runner),
                behind(paths, runner),
            )
            return 0
        try:
            problem = _update_locked(paths, runner)
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)
    return 0 if problem is None else stop(job, problem, notify)


def stop(
    job: str, problem: str, notify: Callable[[str, str], object] | None = None
) -> int:
    """Log why the job doesn't run, alert the owner about a named job, and give the exit code."""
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


@contextmanager
def picking(lock_path: Path) -> Iterator[None]:
    """One job at a time fetches and picks a checkout, so no two move the same one."""
    with open(
        lock_path.with_name(f"{lock_path.stem}-pick{lock_path.suffix}"), "a"
    ) as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def _update_locked(paths: Paths, runner: Runner) -> str | None:
    """Bring the checkout to ``origin/main``; return what went wrong, or None."""
    if not (paths.jobs / ".git").exists():
        return missing(paths)
    return fetch(paths, runner) or move(paths, runner)


def missing(paths: Paths) -> str:
    return f"no jobs checkout at {paths.jobs} (python -m core_lib.jobs_checkout setup)"


def fetch(paths: Paths, runner: Runner) -> str | None:
    rc, _ = runner(["git", "-C", str(paths.jobs), "fetch", "-q", "origin", "main"])
    if rc != 0:
        return f"git fetch of origin main failed (still at {head(paths, runner)})"
    return None


def edited(paths: Paths) -> str:
    return f"the jobs checkout {paths.jobs} has changes"


def started_at() -> float:
    """When this machine last started, in seconds since 1970."""
    for line in Path("/proc/stat").read_text(encoding="utf-8").splitlines():
        if line.startswith("btime "):
            return float(line.split()[1])
    raise OSError("/proc/stat has no start time")


def is_open(path: Path) -> bool:
    """Whether a process we can see has the file open."""
    for fd in Path("/proc").glob("[0-9]*/fd/*"):
        try:
            if fd.samefile(path):
                return True
        except OSError:  # the process ended, or it isn't ours to look at
            continue
    return False


def index_lock(paths: Paths, runner: Runner) -> Path | None:
    """Where git keeps the lock on this checkout's index; None when git can't say."""
    rc, out = runner(
        ["git", "-C", str(paths.jobs), "rev-parse", "--git-path", "index.lock"]
    )
    return paths.jobs / out if rc == 0 and out else None


def was_cut_off(lock: Path | None) -> bool:
    """Whether a restart stopped git half way: its lock is older than the machine's last start and nobody holds it."""
    try:
        return (
            lock is not None
            and lock.stat().st_mtime < started_at()
            and not is_open(lock)
        )
    except OSError:  # no lock, or no way to tell
        return False


def mend(paths: Paths, runner: Runner) -> None:
    """Put right an update that a restart cut off (#5668). Nothing is deleted: git's half-written index is renamed beside
    the lock, and the half-changed files go into a git stash, without the links to the main checkout."""
    lock = index_lock(paths, runner)
    if lock is None or not was_cut_off(lock):
        return
    stamp = time.strftime("%Y%m%d-%H%M%S")
    lock.rename(lock.with_name(f"{lock.name}.cut-off-{stamp}"))
    keep_cache_out(paths, runner)
    label = f"jobs checkout {paths.jobs.name}: update cut off by a restart, found {stamp}"
    for rel in LINKS:  # links to the main checkout aren't leftovers; they are made again below
        if (paths.jobs / rel).is_symlink():
            (paths.jobs / rel).unlink()
    stash = ["stash", "push", "--quiet", "--include-untracked", "--message", label]
    rc, _ = runner(["git", "-C", str(paths.jobs), *stash])
    ensure_links(paths)
    if rc != 0:
        logger.warning("Could not stash the leftovers in {}", paths.jobs)
        return
    logger.warning("{} was cut off by a restart; leftovers are in git stash", paths.jobs)


def move(paths: Paths, runner: Runner) -> str | None:
    """Check out the ``origin/main`` last fetched. Only for a checkout whose lock is held exclusively."""
    mend(paths, runner)
    keep_cache_out(paths, runner)
    if not is_clean(paths, runner):
        return edited(paths)
    before = head(paths, runner)
    rc, _ = runner(
        ["git", "-C", str(paths.jobs), "checkout", "-q", "--detach", "origin/main"]
    )
    if rc != 0:
        return f"could not check out origin/main in {paths.jobs}"
    ensure_links(paths)
    ensure_venv(paths)
    after = head(paths, runner)
    logger.info(
        "Jobs checkout {} at {}{}",
        paths.jobs,
        after,
        "" if after == before else f" (was {before})",
    )
    return None


def behind(paths: Paths, runner: Runner = run) -> int | None:
    """Commits on ``origin/main`` (as last fetched) that this checkout doesn't have; None when git can't say."""
    rc, out = runner(
        ["git", "-C", str(paths.jobs), "rev-list", "--count", "HEAD..origin/main"]
    )
    return int(out) if rc == 0 and out.isdigit() else None


def open_lock(path: Path) -> IO[str]:
    """Left open on purpose: the job inherits it, and the lock lasts until the job ends."""
    return open(path, "a")  # noqa: SIM115


@dataclass
class Claim:
    """A checkout a job may run from, and the open file whose shared lock keeps it from moving."""

    paths: Paths
    lock: IO[str]


def claim(
    paths: Paths,
    runner: Runner = run,
    lock_path: Path = LOCK_PATH,
    make: Callable[[Paths, Runner], int] = setup,
    tell: Callable[[str], object] | None = None,
) -> Claim | str:
    """A checkout at the current ``origin/main``, locked for one job; or what went wrong. ``tell`` hears about a checkout
    skipped because of changes in it."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with picking(lock_path):
        if not (paths.jobs / ".git").exists():
            return missing(paths)
        problem = fetch(paths, runner)
        if problem:
            return problem
        problems: list[str] = []
        held: list[tuple[int, int]] = []
        for n in range(1, MAX_CHECKOUTS + 1):
            one = checkout_paths(paths, n)
            fh = open_lock(checkout_lock(lock_path, n))
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                late = behind(one, runner)
                if late == 0:
                    fcntl.flock(fh, fcntl.LOCK_SH)
                    return Claim(one, fh)
                fh.close()
                if late is not None:
                    held.append((late, n))
                continue
            if not is_made(one) and make(one, runner) != 0:
                problem = f"could not make the jobs checkout {one.jobs}"
            else:
                problem = move(one, runner)
            if problem is None:
                fcntl.flock(fh, fcntl.LOCK_SH)
                return Claim(one, fh)
            fh.close()
            logger.warning("{}; trying the next checkout", problem)
            if tell and problem == edited(one):
                try:
                    tell(problem)
                except (OSError, ValueError) as err:  # a courtesy: the job goes on
                    logger.warning("Alert not sent: {}", err)
            problems.append(problem)
        if not held:
            return "; ".join(problems) or "no jobs checkout can be read"
        late, n = min(held)
        one = checkout_paths(paths, n)
        logger.warning(
            "No jobs checkout is free; running from {} at {}, {} commits behind origin/main",
            one.jobs,
            head(one, runner),
            late,
        )
        fh = open_lock(checkout_lock(lock_path, n))
        fcntl.flock(fh, fcntl.LOCK_SH)
        return Claim(one, fh)


def run_job(
    paths: Paths,
    args: Sequence[str],
    runner: Runner = run,
    lock_path: Path = LOCK_PATH,
    job: str = "",
    even_if_stale: bool = False,
    notify: Callable[[str, str], object] | None = None,
    tell: Callable[[str], object] = alert_edited,
    execve: Callable[[str, list[str], dict[str, str]], object] = os.execve,
) -> int:
    """Replace this process with ``python <args>`` in a checkout at ``origin/main``."""
    try:
        got = claim(paths, runner, lock_path, tell=tell)
    except (
        OSError
    ) as err:  # a full disk, say: the owner hears about it like any other failure
        got = f"could not get a jobs checkout ready ({err})"
    if isinstance(got, str):
        if not even_if_stale or not is_made(paths):
            return stop(job, got, notify)
        logger.warning(
            "{}; running from {} at {} anyway", got, paths.jobs, head(paths, runner)
        )
        fh = open_lock(lock_path)
        fcntl.flock(fh, fcntl.LOCK_SH)
        got = Claim(paths, fh)
    os.set_inheritable(got.lock.fileno(), True)
    os.chdir(got.paths.jobs)
    python = str(got.paths.jobs_venv / "bin" / "python")
    execve(python, [python, *args], {**os.environ, "PWD": str(got.paths.jobs)})
    return 0


def head(paths: Paths, runner: Runner = run) -> str:
    rc, out = runner(["git", "-C", str(paths.jobs), "log", "-1", "--format=%h %cs %s"])
    return out if rc == 0 and out else "unknown"


def status_line(paths: Paths, runner: Runner = run) -> str:
    if not (paths.jobs / ".git").exists():
        return f"Jobs run from {paths.jobs}: not set up (python -m core_lib.jobs_checkout setup)"
    late = behind(paths, runner)
    lag = f", {late} behind origin/main" if late else ""
    keep_cache_out(paths, runner)
    dirty = "" if is_clean(paths, runner) else ", HAS CHANGES"
    return f"Jobs run from {paths.jobs} at {head(paths, runner)}{lag}{dirty}"


def status_lines(paths: Paths, runner: Runner = run) -> list[str]:
    """The first checkout, set up or not, then each extra one that exists."""
    all_of_them = [checkout_paths(paths, n) for n in range(1, MAX_CHECKOUTS + 1)]
    return [
        status_line(one, runner)
        for one in all_of_them
        if one == paths or (one.jobs / ".git").exists()
    ]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    job_args: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, job_args = argv[:cut], argv[cut + 1 :]
    p = argparse.ArgumentParser(
        description="The checkout the scheduled jobs run from (#4933)"
    )
    p.add_argument("command", choices=("setup", "run", "update", "status"))
    p.add_argument(
        "--job",
        default="",
        help="the unit this update runs for (%%n); a failed update alerts the owner about it",
    )
    p.add_argument(
        "--even-if-stale",
        action="store_true",
        help="run: when the update fails, run on the code already there",
    )
    args = p.parse_args(argv)
    if (args.command == "run") != bool(job_args):
        p.error("run, and only run, takes the job's Python arguments after --")
    paths = Paths(main=main_dir(), jobs=jobs_dir())
    if args.command == "setup":
        return setup(paths)
    if args.command == "update":
        return update(paths, job=args.job)
    if args.command == "run":
        return run_job(paths, job_args, job=args.job, even_if_stale=args.even_if_stale)
    print("\n".join(status_lines(paths)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
