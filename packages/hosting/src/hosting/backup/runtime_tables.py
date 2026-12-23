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

- ``--target prod`` reads ``LAKEBASE_DATABASE_URL``, the live site's database since 2026-12-07. It never falls back to
  ``NEON_DATABASE_URL``, the old one: a backup of the wrong database looks like a good one. ``--target dev`` reads
  ``NEON_DATABASE_URL_DEV``; ``--database-url`` overrides both. A Neon pooler host (``-pooler``) is swapped for the
  direct one, as ``make backup-neon`` does.
- It uses the newest ``pg_dump`` installed, because ``pg_dump`` refuses a server newer than itself (the live one is
  Postgres 17). ``--pg-dump`` or ``PG_DUMP`` picks another.
- It writes ``runtime_tables_<target>_<YYYY-MM-DD>.dump`` (``pg_dump -Fc``, no owner, no privileges) and then deletes
  this module's own files for that target in that folder older than ``--keep-days`` (default 30). It never deletes any other file.
- A live dump without one of ``REQUIRED_TABLES`` fails, and nothing is deleted: it is the wrong database or incomplete.
- It only reads the database: ``pg_dump`` takes a snapshot and changes nothing.
- The file holds names, emails and phone numbers. It refuses to write inside this repository's checkout (so it can't
  be committed by mistake), and it never prints the database password.

Google Drive (owner, 2026-12-16)::

    RUNTIME_BACKUP_DRIVE_DIR="/mnt/i/My Drive/open-navigator-private" \
        python -m hosting.backup.runtime_tables --target prod --out /path/to/private/folder --upload-drive

- ``--upload-drive`` copies the finished dump into ``RUNTIME_BACKUP_DRIVE_DIR``, a folder that Google Drive for Desktop
  syncs (the same pattern as ``make backup``). The Drive sign-in stays in the Drive app: this module never sees a
  credential, and the folder path is the only setting. The copy goes through a ``.partial`` file, then the same
  ``--keep-days`` pruning runs in the Drive folder.
- Before copying it checks the size: a dump over Google Drive's daily upload limit (750 GB per account,
  ``--drive-daily-limit-bytes``) is not copied. It logs a warning and exits 0, and the local dump stays.
- ``RUNTIME_BACKUP_DRIVE_DIR`` may also be an rclone folder (``gdrive-work:open-navigator-private``), for a machine where
  the Drive folder isn't mounted. The copy's size is checked on Google's server afterwards. The folder must exist
  already: the job never makes one, so a login switched to another account stops the run instead of filling that one.
- ``--upload-drive-if-set`` is for the timer: it copies when the setting is there and warns when it isn't.

``runtime-backup.timer`` (``packages/hosting/systemd/``) runs this once a day with ``--alert``, which sends a job alert
through ntfy when the run fails (never the error text).

The owner chose the Drive and said yes to a daily read-only run against production (#1775). Restore steps:
``web_docs/docs/deployment/backups.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote, urlparse, urlunparse

from loguru import logger

from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

DEFAULT_KEEP_DAYS = 30
TARGET_ENV = {"prod": "LAKEBASE_DATABASE_URL", "dev": "NEON_DATABASE_URL_DEV"}
FILE_RE = re.compile(
    r"^runtime_tables_(?P<target>prod|dev|custom)_(?P<day>\d{4}-\d{2}-\d{2})\.dump$"
)
REPO_ROOT = Path(__file__).resolve().parents[5]
#: The Google Drive for Desktop folder the dump is copied into with --upload-drive (#1775). A path, never a credential.
DRIVE_DIR_ENV = "RUNTIME_BACKUP_DRIVE_DIR"
#: An rclone folder (``remote:folder``) rather than a path on this machine.
RCLONE_RE = re.compile(r"^[A-Za-z0-9][\w-]*:[^/\\].*$")
#: Live since before 2026-12-23. A dump without one of them is the wrong database or an incomplete copy, so it fails.
#: The rest of RUNTIME_OWNED belongs to features that may not be live yet.
REQUIRED_TABLES = frozenset(
    {
        "user",
        "user_lens_prefs",
        "user_locations",
        "user_signal_prefs",
        "social_follows",
        "contact_submission",
        "stance_response",
        "stance_choice_response",
        "person_claim",
        "person_profile_edit",
        "proximity_alerts",
        "job_application_link",
    }
)
#: Both end well before the timer's own limit (20 minutes), so a hang fails here, where it is cleaned up and alerted.
DUMP_TIMEOUT_S = 8 * 60
RCLONE_TIMEOUT_S = 2 * 60
PG_BIN_ROOT = Path("/usr/lib/postgresql")
#: Google Drive's upload limit per account per day: 750 GB.
DRIVE_DAILY_LIMIT_BYTES = 750 * 1000**3


def runtime_tables() -> list[str]:
    """The tables (and views over them) to dump, sorted so the command is the same every run."""
    return sorted(RUNTIME_OWNED)


def newest_pg_dump(root: Path = PG_BIN_ROOT) -> str:
    """The newest installed ``pg_dump``: the one on PATH can be older than the server, which it then refuses."""
    found = [p for p in root.glob("*/bin/pg_dump") if p.parent.parent.name.isdigit()]
    if not found:
        return "pg_dump"
    return str(max(found, key=lambda p: int(p.parent.parent.name)))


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


def split_password(url: str) -> tuple[str, dict[str, str]]:
    """The URL without its password, and the environment that carries it: a command line is visible to other programs."""
    parts = urlparse(url)
    if not parts.password:
        return url, {}
    netloc = parts.netloc.replace(f":{parts.password}@", "@")
    return urlunparse(parts._replace(netloc=netloc)), {
        "PGPASSWORD": unquote(parts.password)
    }


def missing_tables(
    dump: Path, pg_dump: str = "pg_dump", runner=subprocess.run
) -> list[str]:
    """The REQUIRED_TABLES whose rows aren't in ``dump``. ``pg_dump`` succeeds when only some named tables exist."""
    done = runner(
        [str(Path(pg_dump).with_name("pg_restore")), "--list", str(dump)],
        check=False,
        capture_output=True,
        text=True,
        timeout=RCLONE_TIMEOUT_S,
    )
    if done.returncode != 0:
        raise SystemExit("The new dump can't be read back; nothing was deleted.")
    held = set(re.findall(r" TABLE DATA public (\S+) ", done.stdout))
    return sorted(REQUIRED_TABLES - held)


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


def expired_files(
    out_dir: Path, keep_days: int, today: date, target: str
) -> list[Path]:
    """This module's own dumps of ``target`` in ``out_dir`` dated more than ``keep_days`` before ``today``. Nothing else:
    a dev dump never deletes the live site's."""
    if keep_days < 1:
        raise ValueError(f"--keep-days must be at least 1, got {keep_days}")
    cutoff = today - timedelta(days=keep_days)
    old: list[Path] = []
    for path in sorted(out_dir.iterdir()) if out_dir.is_dir() else []:
        m = FILE_RE.match(path.name)
        if (
            m
            and m.group("target") == target
            and path.is_file()
            and date.fromisoformat(m.group("day")) < cutoff
        ):
            old.append(path)
    return old


def drive_dir_is_set(env: dict[str, str] | None = None) -> bool:
    env = os.environ if env is None else env
    return bool((env.get(DRIVE_DIR_ENV) or "").strip().strip('"').strip("'"))


def _rclone(args: list[str], runner=subprocess.run) -> str:
    """One rclone command's output. A failure stops the run without quoting rclone's message."""
    done = runner(
        ["rclone", *args],
        capture_output=True,
        text=True,
        check=False,
        timeout=RCLONE_TIMEOUT_S,
    )
    if done.returncode != 0:
        raise SystemExit(f"rclone {args[0]} failed with exit code {done.returncode}.")
    return done.stdout


def resolve_drive_dir(
    env: dict[str, str] | None = None, repo_root: Path = REPO_ROOT, rclone=_rclone
) -> Path | str:
    """The Drive folder from ``RUNTIME_BACKUP_DRIVE_DIR``: a path, or an rclone folder (a ``str``). It must exist
    already, and a path must be outside the repository checkout."""
    env = os.environ if env is None else env
    raw = (env.get(DRIVE_DIR_ENV) or "").strip().strip('"').strip("'")
    if not raw:
        raise SystemExit(
            f"--upload-drive needs {DRIVE_DIR_ENV}: the Google Drive for Desktop folder to copy into."
        )
    if RCLONE_RE.match(raw):
        remote = raw.rstrip("/")
        # Fails when the folder isn't there, before anything is dumped. The job never creates it.
        rclone(["lsjson", remote])
        return remote
    drive_dir = check_out_dir(Path(raw), repo_root)
    if not drive_dir.is_dir():
        raise SystemExit(
            f"{DRIVE_DIR_ENV}={drive_dir} is not a folder; is Google Drive for Desktop running and the drive mounted?"
        )
    return drive_dir


def upload_with_rclone(
    dump: Path, remote: str, *, keep_days: int, today: date, rclone=_rclone
) -> str:
    """Copy ``dump`` into the rclone folder, check its size on the server, then prune this module's old files there."""
    size = dump.stat().st_size
    dest = f"{remote}/{dump.name}"
    rclone(["copyto", str(dump), dest])
    stored = json.loads(rclone(["lsjson", "--stat", dest]) or "null") or {}
    if stored.get("Size") != size:
        raise SystemExit(
            f"{dump.name} is not whole on Drive ({stored.get('Size')} of {size} bytes); nothing was deleted there."
        )
    logger.success("Copied {} to Drive ({:,} bytes, checked there)", dump.name, size)
    cutoff = today - timedelta(days=keep_days)
    target = FILE_RE.match(dump.name).group("target")
    for item in json.loads(rclone(["lsjson", "--files-only", remote]) or "[]"):
        m = FILE_RE.match(item["Name"])
        if (
            m
            and m.group("target") == target
            and date.fromisoformat(m.group("day")) < cutoff
        ):
            rclone(["deletefile", f"{remote}/{item['Name']}"])
            logger.info(
                "Deleted {} from Drive (older than {} days)", item["Name"], keep_days
            )
    return dest


def upload_to_drive(
    dump: Path,
    drive_dir: Path | str,
    *,
    keep_days: int,
    today: date,
    limit_bytes: int = DRIVE_DAILY_LIMIT_BYTES,
) -> Path | str | None:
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
    if isinstance(drive_dir, str):
        return upload_with_rclone(dump, drive_dir, keep_days=keep_days, today=today)
    dest = drive_dir / dump.name
    partial = dest.with_name(dest.name + ".partial")
    try:
        shutil.copyfile(dump, partial)
        partial.replace(dest)
    finally:
        partial.unlink(missing_ok=True)
    logger.success("Copied {} to Drive ({:,} bytes)", dest, size)
    for path in expired_files(
        drive_dir, keep_days, today, FILE_RE.match(dump.name).group("target")
    ):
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
        for path in expired_files(out_dir, keep_days, day, label):
            logger.info("Dry run: would delete {}", path.name)
        if drive_dir is not None:
            logger.info("Dry run: would copy {} to {}", out_file.name, drive_dir)
        if isinstance(drive_dir, Path):
            for path in expired_files(drive_dir, keep_days, day, label):
                logger.info("Dry run: would delete {} from Drive", path.name)
        return out_file
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    partial = out_file.with_suffix(".dump.partial")
    bare_url, secret = split_password(url)
    try:
        result = runner(
            dump_command(bare_url, partial, pg_dump),
            check=False,
            env={**os.environ, **secret},
            timeout=DUMP_TIMEOUT_S,
        )
        if result.returncode != 0:
            raise SystemExit(
                f"pg_dump failed with exit code {result.returncode}; nothing was written or deleted."
            )
        partial.chmod(0o600)  # names and emails: this user only
        if target == "prod" and not database_url:
            missing = missing_tables(partial, pg_dump, runner)
            if missing:
                raise SystemExit(
                    f"The dump has no {', '.join(missing)}: wrong database or incomplete. Nothing was kept or deleted."
                )
        partial.replace(out_file)
    finally:
        partial.unlink(missing_ok=True)  # it holds personal data
    logger.success("Wrote {} ({:,} bytes)", out_file, out_file.stat().st_size)
    for path in expired_files(out_dir, keep_days, day, label):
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


def _alert(target: str) -> None:
    """One job alert: which backup failed and when, never the error. A failed send is logged, not raised."""
    try:
        from core_lib.job_watch import send_ntfy

        at = datetime.now().strftime("%H:%M")
        text = (
            f"The daily backup of the app's own tables ({target}) failed at {at}. "
            "Look at: journalctl --user -u runtime-backup.service"
        )
        if not send_ntfy("runtime-backup failed", text, urgent=True):
            logger.info("No JOB_WATCH_NTFY_TOPIC set: alert not sent")
    except Exception as exc:  # noqa: BLE001 — an alert problem never hides the run's own result
        logger.warning("Job alert not sent ({})", type(exc).__name__)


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
        default=os.getenv("PG_DUMP") or newest_pg_dump(),
        help="pg_dump program (default: PG_DUMP, else the newest one installed)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the command and what would be deleted",
    )
    drive = parser.add_mutually_exclusive_group()
    drive.add_argument(
        "--upload-drive",
        action="store_true",
        help=f"also copy the dump into the Google Drive folder in {DRIVE_DIR_ENV}",
    )
    drive.add_argument(
        "--upload-drive-if-set",
        action="store_true",
        help=f"as --upload-drive when {DRIVE_DIR_ENV} is set; otherwise warn and keep the local dump only",
    )
    parser.add_argument(
        "--alert",
        action="store_true",
        help="send a job alert through ntfy when the run fails",
    )
    parser.add_argument(
        "--drive-daily-limit-bytes",
        type=int,
        default=DRIVE_DAILY_LIMIT_BYTES,
        help="skip the Drive copy, with a warning, when the dump is larger (default 750 GB)",
    )
    args = parser.parse_args(argv)
    upload = args.upload_drive
    if args.upload_drive_if_set:
        upload = drive_dir_is_set()
        if not upload:
            logger.warning(
                "{} is not set: the dump stays on this machine only", DRIVE_DIR_ENV
            )
    # A stop from systemd becomes an exception, so the part-written file is removed and the alert goes out.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("Stopped before it finished."))
    try:
        run(
            args.target,
            args.out,
            database_url=args.database_url,
            keep_days=args.keep_days,
            dry_run=args.dry_run,
            pg_dump=args.pg_dump,
            upload_drive=upload,
            drive_limit_bytes=args.drive_daily_limit_bytes,
        )
    except (Exception, SystemExit):
        if args.alert and not args.dry_run:
            _alert(args.target)
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
