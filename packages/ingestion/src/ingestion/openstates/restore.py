"""Restore a monthly OpenStates dump side by side, check it, then repoint (#2183).

The local OpenStates copy is refreshed by restoring data.openstates.org's monthly PostgreSQL dump into a NEW database
named for its month (``openstates_2026_12``), never over the one in use. Steps:

1. **Dumps.** ``<month>-schema.pgdump`` and ``<month>-public.pgdump`` in ``data/cache/openstates/postgres/`` (fetched
   by ``python -m ingestion.openstates.download --postgres --month <m>``; ``--download`` runs that first).
2. **Disk.** Refuses to start when the folder holding the Postgres data (``--data-dir``, default the dump folder) has
   less than ``--min-free-gb`` free (default 40 GB: the ~10 GB data dump restores to roughly three times its size).
3. **Target.** The target database must not exist yet. Nothing is ever dropped: the owner drops old copies.
4. **Restore.** ``CREATE DATABASE``, then ``pg_restore`` of the schema dump, then of the data dump (``--data-only
   --disable-triggers --no-owner --no-privileges``), the recipe in ``web_docs/docs/guides/open-states-legislative-data.md``.
5. **Check.** Counts rows in ``opencivicdata_bill``, ``opencivicdata_person`` and ``opencivicdata_voteevent``. Each must
   be above zero and, when the copy in use can be read, at least ``--min-ratio`` (default 0.95) of its count, so a
   truncated dump never replaces a full one.
6. **Repoint.** Prints the new ``OPENSTATES_DATABASE_URL``; with ``--repoint-env .env`` it rewrites that line in the
   file (the old value is printed, with the password masked, for rolling back).

``--dry-run`` prints the plan and runs nothing. All commands go through a ``Runner`` (``subprocess`` by default), so the
tests run with a fake. Connection URLs are never logged with their password.

``--month current`` means this calendar month in UTC (OpenStates names each monthly dump for the month it is published
in); the batch-jobs page's ``openstates_monthly`` source uses it, so its argv stays a fixed registry constant (#2144).

    python -m ingestion.openstates.restore --month 2026-12 [--target-db openstates_2026_12] [--min-free-gb 40]
        [--server-url "$SERVER_URL"] [--repoint-env .env] [--download] [--dry-run]
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from loguru import logger

from ingestion.openstates.download import CACHE_DIR

MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
TARGET_DB = re.compile(r"^openstates_\d{4}_\d{2}$")
CHECK_TABLES = ("opencivicdata_bill", "opencivicdata_person", "opencivicdata_voteevent")
DEFAULT_MIN_FREE_GB = 40.0
DEFAULT_MIN_RATIO = 0.95
ENV_KEY = "OPENSTATES_DATABASE_URL"
GB = 1024**3


class RestoreRefused(RuntimeError):
    """A check failed before or after the restore. The message says which, never a password."""


Runner = Callable[[Sequence[str]], str]


def run_command(argv: Sequence[str]) -> str:
    """Run a client program (createdb is not needed: psql creates the database) and return its stdout."""
    result = subprocess.run(list(argv), check=True, capture_output=True, text=True)
    return result.stdout


_PASSWORD = re.compile(r"(://[^:/@\s]+:)[^@\s]+@")


def mask(text: str) -> str:
    """Hide the password of every connection URL in ``text`` (a URL, or an argument such as ``--dbname=<url>``)."""
    return _PASSWORD.sub(r"\1***@", text or "")


def with_database(url: str, database: str) -> str:
    return urlunsplit(urlsplit(url)._replace(path=f"/{database}"))


def resolve_month(value: str, today: date | None = None) -> str:
    """``current`` becomes this UTC month as ``YYYY-MM``; any other value is returned as given (checked later)."""
    if value.strip().lower() == "current":
        day = today or datetime.now(UTC).date()
        return f"{day.year:04d}-{day.month:02d}"
    return value


def default_target(month: str) -> str:
    match = MONTH.match(month)
    if not match:
        raise RestoreRefused("--month must look like 2026-12")
    return f"openstates_{match.group(1)}_{match.group(2)}"


def dump_paths(month: str, dump_dir: Path) -> tuple[Path, Path]:
    return dump_dir / f"{month}-schema.pgdump", dump_dir / f"{month}-public.pgdump"


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / GB


@dataclass
class RestorePlan:
    month: str
    target_db: str
    server_url: str
    schema_dump: Path
    data_dump: Path
    data_dir: Path
    min_free_gb: float = DEFAULT_MIN_FREE_GB
    min_ratio: float = DEFAULT_MIN_RATIO
    current_url: str | None = None
    counts: dict[str, int] = field(default_factory=dict)
    previous_counts: dict[str, int] = field(default_factory=dict)

    @property
    def target_url(self) -> str:
        return with_database(self.server_url, self.target_db)

    @property
    def maintenance_url(self) -> str:
        return with_database(self.server_url, "postgres")

    def commands(self) -> list[list[str]]:
        restore = [
            "pg_restore",
            "--no-owner",
            "--no-privileges",
            f"--dbname={self.target_url}",
        ]
        return [
            [
                "psql",
                "-v",
                "ON_ERROR_STOP=1",
                "-d",
                self.maintenance_url,
                "-c",
                f'CREATE DATABASE "{self.target_db}"',
            ],
            [*restore, str(self.schema_dump)],
            [*restore, "--data-only", "--disable-triggers", str(self.data_dump)],
        ]


def build_plan(
    month: str,
    *,
    server_url: str,
    target_db: str | None = None,
    dump_dir: Path = CACHE_DIR / "postgres",
    data_dir: Path | None = None,
    min_free_gb: float = DEFAULT_MIN_FREE_GB,
    min_ratio: float = DEFAULT_MIN_RATIO,
    current_url: str | None = None,
) -> RestorePlan:
    target = target_db or default_target(month)
    if not MONTH.match(month):
        raise RestoreRefused("--month must look like 2026-12")
    if not TARGET_DB.match(target):
        raise RestoreRefused("--target-db must look like openstates_2026_12")
    if current_url and urlsplit(current_url).path.lstrip("/") == target:
        raise RestoreRefused(f"{target} is the database in use; restore into a new one")
    schema_dump, data_dump = dump_paths(month, dump_dir)
    return RestorePlan(
        month=month,
        target_db=target,
        server_url=server_url,
        schema_dump=schema_dump,
        data_dump=data_dump,
        data_dir=data_dir or dump_dir,
        min_free_gb=min_free_gb,
        min_ratio=min_ratio,
        current_url=current_url,
    )


def preflight(
    plan: RestorePlan, runner: Runner, disk_free: Callable[[Path], float] = free_gb
) -> None:
    """Every check before anything is created: the dumps, the disk, and that the target doesn't exist."""
    for path in (plan.schema_dump, plan.data_dump):
        if not path.is_file() or path.stat().st_size == 0:
            raise RestoreRefused(
                f"missing dump {path.name}: run with --download, or download it first"
            )
    free = disk_free(plan.data_dir)
    if free < plan.min_free_gb:
        raise RestoreRefused(
            f"only {free:.1f} GB free under {plan.data_dir}; need {plan.min_free_gb:.0f} GB"
        )
    exists = runner(
        [
            "psql",
            "-At",
            "-d",
            plan.maintenance_url,
            "-c",
            f"SELECT 1 FROM pg_database WHERE datname = '{plan.target_db}'",
        ]
    ).strip()
    if exists:
        raise RestoreRefused(
            f"{plan.target_db} already exists; it is never overwritten or dropped here"
        )


def count_rows(url: str, runner: Runner) -> dict[str, int]:
    counts = {}
    for table in CHECK_TABLES:
        out = runner(
            ["psql", "-At", "-d", url, "-c", f"SELECT count(*) FROM public.{table}"]
        ).strip()
        counts[table] = int(out or 0)
    return counts


def check_counts(plan: RestorePlan) -> None:
    for table in CHECK_TABLES:
        new = plan.counts.get(table, 0)
        if new <= 0:
            raise RestoreRefused(
                f"{table} is empty in {plan.target_db}; not repointing"
            )
        old = plan.previous_counts.get(table)
        if old and new < old * plan.min_ratio:
            raise RestoreRefused(
                f"{table} has {new:,} rows in {plan.target_db}, below {plan.min_ratio:.0%} of the {old:,} in use; "
                "not repointing"
            )


def repoint_env(env_file: Path, new_url: str) -> str | None:
    """Set ``OPENSTATES_DATABASE_URL`` in ``env_file`` (added when missing); returns the old value, if any."""
    lines = (
        env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []
    )
    old = None
    out = []
    for line in lines:
        if re.match(rf"^\s*(export\s+)?{ENV_KEY}\s*=", line):
            if old is None:
                old = line.split("=", 1)[1].strip().strip("'\"")
                out.append(f"{ENV_KEY}={new_url}")
            continue  # drop duplicates
        out.append(line)
    if old is None:
        out.append(f"{ENV_KEY}={new_url}")
    env_file.write_text("\n".join(out) + "\n", encoding="utf-8")
    return old


def restore(
    plan: RestorePlan,
    runner: Runner = run_command,
    *,
    disk_free: Callable[[Path], float] = free_gb,
    env_file: Path | None = None,
) -> RestorePlan:
    preflight(plan, runner, disk_free)
    if plan.current_url:
        try:
            plan.previous_counts = count_rows(plan.current_url, runner)
        except (subprocess.CalledProcessError, ValueError):
            logger.warning(
                "could not count rows in the copy in use ({}); checking the new one alone",
                mask(plan.current_url),
            )
    for argv in plan.commands():
        logger.info(
            "running {}", argv[0] if argv[0] != "psql" else "psql CREATE DATABASE"
        )
        runner(argv)
    plan.counts = count_rows(plan.target_url, runner)
    check_counts(plan)
    logger.success(
        "restored {}: {}",
        plan.target_db,
        ", ".join(f"{t} {n:,}" for t, n in plan.counts.items()),
    )
    if env_file is not None:
        old = repoint_env(env_file, plan.target_url)
        logger.success(
            "{} now points at {} (was {})",
            ENV_KEY,
            plan.target_db,
            mask(old) if old else "unset",
        )
    return plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Restore a monthly OpenStates dump into a new database (#2183)"
    )
    parser.add_argument(
        "--month", required=True, help="dump month, e.g. 2026-12, or 'current' for this UTC month"
    )
    parser.add_argument(
        "--target-db", help="new database name (default openstates_<yyyy>_<mm>)"
    )
    parser.add_argument("--min-free-gb", type=float, default=DEFAULT_MIN_FREE_GB)
    parser.add_argument("--min-ratio", type=float, default=DEFAULT_MIN_RATIO)
    parser.add_argument(
        "--server-url", help=f"server to restore on (default: {ENV_KEY}'s server)"
    )
    parser.add_argument(
        "--data-dir", type=Path, help="folder on the disk that holds the Postgres data"
    )
    parser.add_argument("--dump-dir", type=Path, default=CACHE_DIR / "postgres")
    parser.add_argument(
        "--repoint-env",
        type=Path,
        help=f"rewrite {ENV_KEY} in this file after the checks pass",
    )
    parser.add_argument(
        "--download", action="store_true", help="download the month's dumps first"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the plan; run nothing"
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    runner: Runner | None = None,
    disk_free: Callable[[Path], float] | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    args.month = resolve_month(args.month)
    current = (os.getenv(ENV_KEY) or "").strip() or None
    server = args.server_url or current
    if not server:
        logger.error("give --server-url or set {}", ENV_KEY)
        return 2
    try:
        plan = build_plan(
            args.month,
            server_url=server,
            target_db=args.target_db,
            dump_dir=args.dump_dir,
            data_dir=args.data_dir,
            min_free_gb=args.min_free_gb,
            min_ratio=args.min_ratio,
            current_url=current,
        )
        if args.dry_run:
            print(
                f"Dry run: restore {args.month} into {plan.target_db} on {mask(plan.server_url)}"
            )
            for cmd in plan.commands():
                print("  " + " ".join(mask(part) for part in cmd))
            print(
                f"  then check {', '.join(CHECK_TABLES)} (>= {plan.min_ratio:.0%} of the copy in use)"
            )
            return 0
        if args.download:
            import asyncio

            from ingestion.openstates.download import download_postgres

            asyncio.run(download_postgres(month=args.month))
        restore(
            plan,
            runner or run_command,
            disk_free=disk_free or free_gb,
            env_file=args.repoint_env,
        )
    except RestoreRefused as exc:
        logger.error("refused: {}", exc)
        return 1
    except subprocess.CalledProcessError as exc:
        logger.error(
            "{} failed with exit code {}; {} is left for you to inspect or drop",
            exc.cmd[0],
            exc.returncode,
            plan.target_db,
        )
        return 1
    if not args.repoint_env:
        print(
            f"Set {ENV_KEY}={mask(plan.target_url)} (password as before) to use the new copy."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
