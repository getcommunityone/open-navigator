"""Dump the tables the running app writes to one dated file, and keep only the newest days of them (#1775).

The live app writes readers' answers, accounts, contact messages, alerts and the other tables in ``RUNTIME_OWNED``
(``hosting.neon.sync_public_to_neon``). ``make backup-neon`` and ``make backup-public`` leave those tables out on
purpose, so a snapshot can be shared without personal data. This module is the private complement: it dumps **only**
those tables, so they can be kept somewhere private. The table list comes from ``RUNTIME_OWNED``, so the two can't
drift.

Run it::

    python -m hosting.backup.runtime_tables --target dev --out /path/to/private/folder --dry-run
    python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder
    python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --keep-days 30

- ``--target prod`` reads ``NEON_DATABASE_URL``; ``--target dev`` reads ``NEON_DATABASE_URL_DEV``; ``--database-url``
  overrides both. The pooler host (``-pooler``) is swapped for the direct one, as ``make backup-neon`` does.
- It writes ``runtime_tables_<target>_<YYYY-MM-DD>.dump`` (``pg_dump -Fc``, no owner, no privileges) and then deletes
  this module's own files in that folder older than ``--keep-days`` (default 30). It never deletes any other file.
- It only reads the database: ``pg_dump`` takes a snapshot and changes nothing.
- The file holds names, emails and phone numbers. It refuses to write inside this repository's checkout (so it can't
  be committed by mistake), and it never prints the database password.

Google Drive (owner, 2026-12-16)::

    RUNTIME_BACKUP_DRIVE_DIR="/mnt/i/My Drive/CommunityOne/open-navigator-private" \
        python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --upload-drive

- ``--upload-drive`` copies the finished dump into ``RUNTIME_BACKUP_DRIVE_DIR``, a folder that Google Drive for Desktop
  syncs (the same pattern as ``make backup``). The Drive sign-in stays in the Drive app: this module never sees a
  credential, and the folder path is the only setting. The copy goes through a ``.partial`` file, then the same
  ``--keep-days`` pruning runs in the Drive folder.
- Before copying it checks the size: a dump over Google Drive's daily upload limit (750 GB per account,
  ``--drive-daily-limit-bytes``) is not copied. It logs a warning and exits 0, and the local dump stays.

The owner chose the Drive and said yes to a daily read-only run against production (#1775). Restore steps:
``web_docs/docs/deployment/backups.md``.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from loguru import logger

from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

DEFAULT_KEEP_DAYS = 30
TARGET_ENV = {"prod": "NEON_DATABASE_URL", "dev": "NEON_DATABASE_URL_DEV"}
FILE_RE = re.compile(
    r"^runtime_tables_(?P<target>prod|dev|custom)_(?P<day>\d{4}-\d{2}-\d{2})\.dump$"
)
REPO_ROOT = Path(__file__).resolve().parents[5]
#: The Google Drive for Desktop folder the dump is copied into with --upload-drive (#1775). A path, never a credential.
DRIVE_DIR_ENV = "RUNTIME_BACKUP_DRIVE_DIR"
#: Google Drive's upload limit per account per day: 750 GB.
DRIVE_DAILY_LIMIT_BYTES = 750 * 1000**3


def runtime_tables() -> list[str]:
    """The tables (and views over them) to dump, sorted so the command is the same every run."""
    return sorted(RUNTIME_OWNED)


def direct_url(url: str) -> str:
    """Neon's pooler host can't serve pg_dump; use the direct host, as ``make backup-neon`` does."""
    return url.replace("-pooler", "")


def redact(url: str) -> str:
    """The URL with its password replaced, safe to log."""
    parts = urlparse(url)
    if not parts.password:
        return url
    netloc = parts.netloc.replace(f":{parts.password}@", ":***@")
    return urlunparse(parts._replace(netloc=netloc))


def resolve_url(
    target: str, database_url: str | None, env: dict[str, str] | None = None
) -> str:
    """The database to read: ``--database-url``, else the target's environment variable."""
    env = os.environ if env is None else env
    if database_url and database_url.strip():
        return direct_url(database_url.strip())
    name = TARGET_ENV[target]
    url = (env.get(name) or "").strip().strip('"').strip("'")
    if not url:
        raise SystemExit(
            f"{name} is not set; pass --database-url or set it for --target {target}."
        )
    return direct_url(url)


def file_name(target: str, day: date) -> str:
    return f"runtime_tables_{target}_{day.isoformat()}.dump"


def dump_command(url: str, out_file: Path, pg_dump: str = "pg_dump") -> list[str]:
    """``pg_dump`` of only the runtime tables, custom format, without owners or grants."""
    cmd = [pg_dump, "--no-owner", "--no-privileges", "-Fc"]
    for table in runtime_tables():
        cmd += ["--table", f'public."{table}"']
    cmd += ["--file", str(out_file), url]
    return cmd


def check_out_dir(out_dir: Path, repo_root: Path = REPO_ROOT) -> Path:
    """Refuse a folder inside the repository checkout: the dump holds personal data and must never be committed."""
    resolved = out_dir.expanduser().resolve()
    root = repo_root.resolve()
    if resolved == root or root in resolved.parents:
        raise SystemExit(
            f"--out {resolved} is inside the repository checkout; keep this backup outside it."
        )
    return resolved


def expired_files(out_dir: Path, keep_days: int, today: date) -> list[Path]:
    """This module's own dumps in ``out_dir`` dated more than ``keep_days`` before ``today``. Nothing else."""
    if keep_days < 1:
        raise ValueError(f"--keep-days must be at least 1, got {keep_days}")
    cutoff = today - timedelta(days=keep_days)
    old: list[Path] = []
    for path in sorted(out_dir.iterdir()) if out_dir.is_dir() else []:
        m = FILE_RE.match(path.name)
        if m and path.is_file() and date.fromisoformat(m.group("day")) < cutoff:
            old.append(path)
    return old


def resolve_drive_dir(
    env: dict[str, str] | None = None, repo_root: Path = REPO_ROOT
) -> Path:
    """The Drive folder from ``RUNTIME_BACKUP_DRIVE_DIR``; it must exist (Drive for Desktop is running) and be outside
    the repository checkout."""
    env = os.environ if env is None else env
    raw = (env.get(DRIVE_DIR_ENV) or "").strip().strip('"').strip("'")
    if not raw:
        raise SystemExit(
            f"--upload-drive needs {DRIVE_DIR_ENV}: the Google Drive for Desktop folder to copy into."
        )
    drive_dir = check_out_dir(Path(raw), repo_root)
    if not drive_dir.is_dir():
        raise SystemExit(
            f"{DRIVE_DIR_ENV}={drive_dir} is not a folder; is Google Drive for Desktop running and the drive mounted?"
        )
    return drive_dir


def upload_to_drive(
    dump: Path,
    drive_dir: Path,
    *,
    keep_days: int,
    today: date,
    limit_bytes: int = DRIVE_DAILY_LIMIT_BYTES,
) -> Path | None:
    """Copy ``dump`` into the Drive folder and prune this module's old files there. ``None`` (with a warning) when the
    dump is over the daily upload limit: nothing is copied or deleted then."""
    size = dump.stat().st_size
    if size > limit_bytes:
        logger.warning(
            "Not copied to Drive: {} is {:,} bytes, over the daily upload limit of {:,} bytes. The local dump stays.",
            dump.name,
            size,
            limit_bytes,
        )
        return None
    dest = drive_dir / dump.name
    partial = dest.with_name(dest.name + ".partial")
    shutil.copyfile(dump, partial)
    partial.replace(dest)
    logger.success("Copied {} to Drive ({:,} bytes)", dest, size)
    for path in expired_files(drive_dir, keep_days, today):
        path.unlink()
        logger.info("Deleted {} from Drive (older than {} days)", path.name, keep_days)
    return dest


def run(
    target: str,
    out_dir: Path,
    *,
    database_url: str | None = None,
    keep_days: int = DEFAULT_KEEP_DAYS,
    dry_run: bool = False,
    pg_dump: str = "pg_dump",
    today: date | None = None,
    runner=subprocess.run,
    env: dict[str, str] | None = None,
    repo_root: Path = REPO_ROOT,
    upload_drive: bool = False,
    drive_limit_bytes: int = DRIVE_DAILY_LIMIT_BYTES,
) -> Path:
    """Dump the runtime tables to a dated file in ``out_dir``, then prune this module's files older than ``keep_days``.
    With ``upload_drive``, copy the dump into the Drive folder too (checked before anything is dumped)."""
    day = today or datetime.now(timezone.utc).date()
    url = resolve_url(target, database_url, env)
    out_dir = check_out_dir(out_dir, repo_root)
    drive_dir = resolve_drive_dir(env, repo_root) if upload_drive else None
    label = "custom" if database_url else target
    out_file = out_dir / file_name(label, day)
    cmd = dump_command(url, out_file, pg_dump)
    host = urlparse(url).hostname or "?"
    logger.info(
        "Dumping {} runtime tables from {} to {}", len(runtime_tables()), host, out_file
    )
    if dry_run:
        logger.info("Dry run: {}", " ".join(cmd[:-1] + [redact(url)]))
        for path in expired_files(out_dir, keep_days, day):
            logger.info("Dry run: would delete {}", path.name)
        if drive_dir is not None:
            logger.info("Dry run: would copy {} to {}", out_file.name, drive_dir)
            for path in expired_files(drive_dir, keep_days, day):
                logger.info("Dry run: would delete {} from Drive", path.name)
        return out_file
    out_dir.mkdir(parents=True, exist_ok=True)
    partial = out_file.with_suffix(".dump.partial")
    cmd = dump_command(url, partial, pg_dump)
    result = runner(cmd, check=False)
    if result.returncode != 0:
        partial.unlink(missing_ok=True)
        raise SystemExit(
            f"pg_dump failed with exit code {result.returncode}; nothing was written or deleted."
        )
    partial.replace(out_file)
    logger.success("Wrote {} ({:,} bytes)", out_file, out_file.stat().st_size)
    for path in expired_files(out_dir, keep_days, day):
        path.unlink()
        logger.info("Deleted {} (older than {} days)", path.name, keep_days)
    if drive_dir is not None:
        upload_to_drive(
            out_file,
            drive_dir,
            keep_days=keep_days,
            today=day,
            limit_bytes=drive_limit_bytes,
        )
    return out_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--target",
        choices=sorted(TARGET_ENV),
        required=True,
        help="prod or dev database",
    )
    parser.add_argument(
        "--out", type=Path, required=True, help="private folder outside this repository"
    )
    parser.add_argument(
        "--database-url", help="override the target's environment variable"
    )
    parser.add_argument(
        "--keep-days",
        type=int,
        default=DEFAULT_KEEP_DAYS,
        help="days of dumps to keep (default 30)",
    )
    parser.add_argument(
        "--pg-dump",
        default=os.getenv("PG_DUMP", "pg_dump"),
        help="pg_dump program (default pg_dump)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the command and what would be deleted",
    )
    parser.add_argument(
        "--upload-drive",
        action="store_true",
        help=f"also copy the dump into the Google Drive for Desktop folder in {DRIVE_DIR_ENV}",
    )
    parser.add_argument(
        "--drive-daily-limit-bytes",
        type=int,
        default=DRIVE_DAILY_LIMIT_BYTES,
        help="skip the Drive copy, with a warning, when the dump is larger (default 750 GB)",
    )
    args = parser.parse_args(argv)
    run(
        args.target,
        args.out,
        database_url=args.database_url,
        keep_days=args.keep_days,
        dry_run=args.dry_run,
        pg_dump=args.pg_dump,
        upload_drive=args.upload_drive,
        drive_limit_bytes=args.drive_daily_limit_bytes,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
