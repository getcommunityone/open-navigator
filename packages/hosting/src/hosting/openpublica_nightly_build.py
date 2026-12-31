"""Build the Open Publica serving models after the nightly bronze pull (#4231).

The 3 a.m. pull (`ingestion.openpublica.load --nightly`) fills bronze only. This command rebuilds the named
staging and mart models so `public.meeting_openpublica` (and the API) pick up the night's meetings without a
hand-run dbt. It goes through ``hosting.dbt_guard`` with ``--wait-minutes 0``: when another build holds the
lock, the night skips the rebuild (exit 0) instead of queuing for hours. A real dbt failure exits non-zero so
the oneshot unit shows in ``systemctl --user --failed``; the pull unit stays successful on its own.

    python -m hosting.openpublica_nightly_build
    python -m hosting.openpublica_nightly_build --dry-run

Models (no ``+``): seed ``openpublica_government_override``, then the named list in ``NIGHTLY_MODELS``
(meetings, spoken dates, votes/comments, YouTube mirror, ``meeting_source_map`` and its Open Publica
overlap upstream). See ``web_docs/docs/data-sources/openpublica.md``.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional, Sequence

from loguru import logger

from hosting import dbt_guard

#: Exact models rebuilt each night (#4231). Keep this list named — never a ``+model`` walk.
#: Includes tables the site reads for the same meetings (owner, 2026-12-18 on #4483).
NIGHTLY_MODELS: tuple[str, ...] = (
    "stg_openpublica__governments",
    "stg_openpublica__meetings",
    "openpublica_jurisdiction_crosswalk",
    "int_openpublica_meeting__spoken_date",
    "int_openpublica_meeting__title_date",
    "meeting_openpublica",
    "int_openpublica_summary__bullet",
    "openpublica_meeting_vote",
    "int_openpublica_comment__speaker",
    "int_openpublica_comment__vote_candidate",
    "openpublica_meeting_comment",
    "openpublica_youtube_mirror",
    "int_openpublica_meeting__platform_date",
    "int_meeting_copy__overlap",
    "meeting_source_map",
)

SEED_NAME = "openpublica_government_override"
EXIT_OK = 0
EXIT_FAIL = 1


def repo_root(start: Optional[Path] = None) -> Path:
    """Checkout root that holds ``dbt_project/`` (worktree or main)."""
    here = (start or Path.cwd()).resolve()
    for root in (here, *here.parents):
        if (root / "dbt_project" / "dbt_project.yml").is_file():
            return root
    raise FileNotFoundError("dbt_project/dbt_project.yml not found above " + str(here))


def dbt_project_dir(root: Optional[Path] = None) -> Path:
    return (root or repo_root()) / "dbt_project"


def _run_guarded(dbt_args: Sequence[str], *, cwd: Path, wait_minutes: float = 0.0) -> int:
    """Run ``python -m hosting.dbt_guard --wait-minutes N -- …``. Returns the process exit code."""
    cmd = [
        sys.executable,
        "-m",
        "hosting.dbt_guard",
        "--wait-minutes",
        str(wait_minutes),
        "--",
        *dbt_args,
    ]
    env = dict(os.environ)
    env.setdefault("DBT_PROFILES_DIR", str(cwd))
    logger.info("{}", " ".join(cmd))
    return subprocess.run(cmd, cwd=str(cwd), env=env, check=False).returncode


def run_nightly_build(
    *,
    project_dir: Optional[Path] = None,
    wait_minutes: float = 0.0,
    dry_run: bool = False,
    run_guarded=_run_guarded,
) -> int:
    """Seed override + run named Open Publica models. Busy lock → exit 0 (skip)."""
    project = project_dir or dbt_project_dir()
    if not (project / "dbt_project.yml").is_file():
        logger.error("No dbt project at {}", project)
        return EXIT_FAIL

    steps: List[List[str]] = [
        ["seed", "--select", SEED_NAME],
        ["run", "--select", *NIGHTLY_MODELS],
    ]
    if dry_run:
        for step in steps:
            logger.info("dry-run: dbt {}", " ".join(step))
        logger.info("dry-run: models={}", ",".join(NIGHTLY_MODELS))
        return EXIT_OK

    started = time.monotonic()
    for step in steps:
        code = run_guarded(step, cwd=project, wait_minutes=wait_minutes)
        if code == dbt_guard.EXIT_BUSY:
            logger.warning(
                "Open Publica nightly dbt skipped: another build holds the lock (exit {}). "
                "Pull still counts as done; try again after that build finishes.",
                dbt_guard.EXIT_BUSY,
            )
            return EXIT_OK
        if code != 0:
            logger.error("Open Publica nightly dbt failed on `dbt {}` (exit {})", " ".join(step), code)
            return EXIT_FAIL

    minutes = (time.monotonic() - started) / 60
    logger.success(
        "Open Publica nightly dbt done in {:.1f} minutes ({})",
        minutes,
        ", ".join(NIGHTLY_MODELS),
    )
    return EXIT_OK


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m hosting.openpublica_nightly_build",
        description="Rebuild Open Publica serving models after the nightly bronze pull (#4231).",
    )
    parser.add_argument(
        "--wait-minutes",
        type=float,
        default=0.0,
        help="how long to wait for another dbt build (default 0: skip when busy)",
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        help="dbt_project directory (default: <repo>/dbt_project)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the seed and run selections; write nothing",
    )
    opts = parser.parse_args(argv)
    return run_nightly_build(
        project_dir=opts.project_dir,
        wait_minutes=opts.wait_minutes,
        dry_run=opts.dry_run,
    )


if __name__ == "__main__":
    raise SystemExit(main())
