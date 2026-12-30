"""Install the repo's systemd user units on the warehouse machine and report drift (#4897).

Scheduled jobs are systemd user units kept in the repo (``packages/*/systemd/``, ``packages/*/deploy/``). They used to
be installed by hand-copying, and the installed copies drifted: on 2026-12-20 the Open Publica pull was missing its
dbt rebuild (#4231) and two timers had never been installed. This command compares the repo with
``~/.config/systemd/user`` and installs what is missing or changed.

    python -m core_lib.systemd_units status
    python -m core_lib.systemd_units install --dry-run
    python -m core_lib.systemd_units install
    python -m core_lib.systemd_units install topic-nightly

``install`` with no names copies every unit that is missing or different, keeps a dated backup of each installed copy
it replaces, reloads systemd and enables the timers it installed for the first time. A timer that is already installed
keeps its enabled or disabled state, so a timer someone turned off stays off. A long-running service with no timer of
its own (``youtube-continuous``) is installed only when named, and is never started: starting it is a separate step.
Named units (a file name, or a stem such as ``topic-nightly`` for its service and timer) are installed even when the
same, and their timers enabled.

Nothing here publishes, deletes a unit or calls a model. ``status`` only reads.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from loguru import logger

from core_lib.paths import find_repo_root, repo_root

UNIT_GLOBS = (
    "packages/*/systemd/*.service",
    "packages/*/systemd/*.timer",
    "packages/*/deploy/*.service",
)
BACKUP_DIR_NAME = ".open-navigator-backup"
MISSING, DIFFERS, SAME = "missing", "differs", "same"

#: Runs ``systemctl --user <args>`` and returns (exit code, stdout). Injected in tests.
Systemctl = Callable[[Sequence[str]], tuple[int, str]]


def run_systemctl(args: Sequence[str]) -> tuple[int, str]:
    proc = subprocess.run(
        ["systemctl", "--user", *args], capture_output=True, text=True, check=False
    )
    return proc.returncode, proc.stdout.strip()


def default_unit_dir() -> Path:
    return Path.home() / ".config" / "systemd" / "user"


@dataclass(frozen=True)
class UnitFile:
    name: str
    source: Path
    state: str
    #: A service with its own [Install] section and no timer: it runs all the time, so it is installed only by name.
    standing: bool

    @property
    def is_timer(self) -> bool:
        return self.name.endswith(".timer")

    @property
    def stem(self) -> str:
        return self.name.rsplit(".", 1)[0]


def find_unit_files(root: Path) -> list[Path]:
    found: dict[str, Path] = {}
    for pattern in UNIT_GLOBS:
        for path in sorted(root.glob(pattern)):
            if path.name in found and found[path.name] != path:
                raise ValueError(
                    f"two unit files named {path.name}: {found[path.name]} and {path}"
                )
            found[path.name] = path
    return [found[n] for n in sorted(found)]


def _is_standing(path: Path, names: set[str]) -> bool:
    if not path.name.endswith(".service"):
        return False
    stem = path.name[: -len(".service")]
    if f"{stem}.timer" in names:
        return False
    return (
        re.search(r"^\s*\[Install\]", path.read_text(encoding="utf-8"), re.MULTILINE)
        is not None
    )


def unit_status(root: Path, unit_dir: Path) -> list[UnitFile]:
    paths = find_unit_files(root)
    names = {p.name for p in paths}
    out = []
    for path in paths:
        installed = unit_dir / path.name
        if not installed.exists():
            state = MISSING
        elif installed.read_bytes() == path.read_bytes():
            state = SAME
        else:
            state = DIFFERS
        out.append(UnitFile(path.name, path, state, _is_standing(path, names)))
    return out


def outdated_units(root: Path, unit_dir: Path) -> list[str]:
    """Names of the installed units that no longer match the repository's. One never installed isn't listed."""
    return [u.name for u in unit_status(root, unit_dir) if u.state == DIFFERS]


def select_units(
    units: Sequence[UnitFile], wanted: Iterable[str] = ()
) -> list[UnitFile]:
    """The units ``install`` copies: the named ones (by file name or stem), or else every missing or changed one that
    isn't a standing service."""
    wanted = list(wanted)
    if wanted:
        by_name = {u.name: u for u in units}
        picked: list[UnitFile] = []
        for w in wanted:
            matches = (
                [by_name[w]] if w in by_name else [u for u in units if u.stem == w]
            )
            if not matches:
                raise KeyError(f"no unit named {w} in the repo")
            # A timer named on its own brings its service, so enabling it never points at a missing unit.
            matches += (
                [u for u in units if u.stem == matches[0].stem and u not in matches]
                if matches[0].is_timer
                else []
            )
            picked += [u for u in matches if u not in picked]
        return picked
    return [u for u in units if u.state != SAME and not u.standing]


def timers_to_enable(picked: Sequence[UnitFile], named: bool) -> list[str]:
    """Timers installed for the first time, or any named timer. An installed timer keeps its state otherwise."""
    return [u.name for u in picked if u.is_timer and (named or u.state == MISSING)]


def install(
    picked: Sequence[UnitFile],
    unit_dir: Path,
    *,
    named: bool,
    dry_run: bool = False,
    systemctl: Systemctl = run_systemctl,
    now: datetime | None = None,
) -> int:
    enable = timers_to_enable(picked, named)
    if not picked:
        logger.info("Every unit matches the repo; nothing to install")
        return 0
    stamp = (now or datetime.now()).strftime("%Y%m%dT%H%M%S")
    backup_dir = unit_dir / BACKUP_DIR_NAME
    for u in picked:
        target = unit_dir / u.name
        what = {MISSING: "install", DIFFERS: "update", SAME: "reinstall"}[u.state]
        logger.info("{}{} {}", "would " if dry_run else "", what, u.name)
        if dry_run:
            continue
        unit_dir.mkdir(parents=True, exist_ok=True)
        if target.exists() and u.state == DIFFERS:
            backup_dir.mkdir(exist_ok=True)
            shutil.copy2(target, backup_dir / f"{u.name}.{stamp}")
        try:
            shutil.copyfile(u.source, target)
        except OSError as exc:
            logger.error("could not copy {}: {}; nothing enabled", u.name, exc)
            systemctl(["daemon-reload"])
            return 1
    for name in enable:
        logger.info("{}enable and start {}", "would " if dry_run else "", name)
    if dry_run:
        return 0
    rc, _ = systemctl(["daemon-reload"])
    if rc != 0:
        logger.error("systemctl --user daemon-reload failed ({})", rc)
        return 1
    failed = 0
    for name in enable:
        rc, _ = systemctl(["enable", "--now", name])
        if rc != 0:
            logger.error("could not enable {} ({})", name, rc)
            failed += 1
    for u in picked:
        if u.standing:
            logger.warning(
                "{} is a long-running service: installed, not started (systemctl --user enable --now {})",
                u.name,
                u.name,
            )
    if not failed:
        logger.success(
            "{} unit(s) installed, {} timer(s) enabled", len(picked), len(enable)
        )
    return 1 if failed else 0


def timer_line(name: str, systemctl: Systemctl) -> str:
    _, enabled = systemctl(["is-enabled", name])
    # list-timers gives the next run for calendar and boot-relative timers alike (job-watch uses OnUnitActiveSec).
    _, listed = systemctl(["list-timers", "--all", "--no-legend", name])
    words = listed.split()
    text = enabled or "unknown"
    if len(words) >= 4 and words[0] not in ("-", "n/a"):
        text += f", next {' '.join(words[:4])}"
    return text


def render_status(
    units: Sequence[UnitFile], unit_dir: Path, systemctl: Systemctl
) -> str:
    width = max((len(u.name) for u in units), default=10)
    lines = [f"Repo units against {unit_dir}:"]
    for u in units:
        extra = ""
        if u.is_timer and u.state != MISSING:
            extra = "  " + timer_line(u.name, systemctl)
        elif u.standing:
            extra = "  long-running service: installed only by name"
        lines.append(f"  {u.name:<{width}}  {u.state:<7}{extra}")
    todo = [u for u in units if u.state != SAME and not u.standing]
    lines.append(
        f"{len(todo)} to install or update: python -m core_lib.systemd_units install"
        if todo
        else "Every scheduled unit matches the repo."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None, *, systemctl: Systemctl = run_systemctl) -> int:
    p = argparse.ArgumentParser(
        description="Install the repo's systemd user units and report drift (#4897)"
    )
    p.add_argument("--repo-root", type=Path, default=None)
    p.add_argument("--unit-dir", type=Path, default=None)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="compare the repo's units with the installed ones")
    ins = sub.add_parser("install", help="install missing or changed units")
    ins.add_argument(
        "units",
        nargs="*",
        help="unit file names or stems; default: every missing or changed unit",
    )
    ins.add_argument(
        "--dry-run", action="store_true", help="say what would change; change nothing"
    )
    args = p.parse_args(argv)

    # The checkout you run it from, not the one the package was installed from (an editable install points at main).
    root = args.repo_root or find_repo_root(Path.cwd()) or repo_root(__file__)
    unit_dir = args.unit_dir or default_unit_dir()
    units = unit_status(root, unit_dir)
    if args.command == "status":
        print(render_status(units, unit_dir, systemctl))
        from core_lib import jobs_checkout as jc

        paths = jc.Paths(main=jc.main_dir(), jobs=jc.jobs_dir())
        print("\n".join(jc.status_lines(paths)))
        return 0
    try:
        picked = select_units(units, args.units)
    except KeyError as exc:
        logger.error("{}", exc.args[0])
        return 2
    return install(
        picked,
        unit_dir,
        named=bool(args.units),
        dry_run=args.dry_run,
        systemctl=systemctl,
    )


if __name__ == "__main__":
    sys.exit(main())
