"""Clear obituary submitters' and removal requesters' emails 90 days after they wrote (#3243).

``obituary`` and ``obituary_removal_request`` live in the API's own database (``api.models.Obituary``,
``api.models.ObituaryRemovalRequest``). The rule in ``web_docs/docs/development/obituary-module.md``: set
``obituary.submitter_email`` and ``obituary_removal_request.requester_email`` to NULL (and the request's free-text
``reason`` to empty) once ``created_at`` is more than 90 days old, and keep the rest of each row. A removal request after that is still honoured; it just can't be matched to
the submitter's email (AGENTS.md, "Correction and removal").

Run it::

    python -m hosting.retention.obituary --dry-run      # count only
    python -m hosting.retention.obituary                # clear

The database is chosen as in ``hosting.retention.contact_submission``. It prints counts and the target host and
database, and never prints an email.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from typing import Any
from urllib.parse import urlparse

from loguru import logger

from hosting.retention.contact_submission import URL_ENV_NAMES, cutoff_for, describe_target, resolve_database_url

DEFAULT_DAYS = 90

# (table, column checked, SET clause). Fixed names only: no request text reaches this SQL. A removal request's
# reason is free text that may name private people, so it is cleared with the email (to '', the column is NOT NULL).
TARGETS = (
    ("obituary", "submitter_email", "submitter_email = NULL"),
    ("obituary_removal_request", "requester_email", "requester_email = NULL, reason = ''"),
)


def clear_expired_emails(conn: Any, *, days: int = DEFAULT_DAYS, now: datetime | None = None,
                         dry_run: bool = False, param: str = "%s") -> dict[str, int]:
    """Null each target's email on rows older than ``days`` days; return the count per table.

    ``dry_run`` only counts. ``param`` is the DB-API placeholder (``%s`` for psycopg2, ``?`` for sqlite3). Both
    tables are cleared in one transaction.
    """
    cutoff = cutoff_for(days, now)
    out: dict[str, int] = {}
    cur = conn.cursor()
    try:
        for table, col, set_sql in TARGETS:
            where = f"created_at < {param} AND {col} IS NOT NULL"
            if dry_run:
                cur.execute(f"SELECT count(*) FROM {table} WHERE {where}", (cutoff,))
                out[table] = int(cur.fetchone()[0])
            else:
                cur.execute(f"UPDATE {table} SET {set_sql} WHERE {where}", (cutoff,))
                out[table] = int(cur.rowcount)
        if not dry_run:
            conn.commit()
        return out
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m hosting.retention.obituary",
                                description="Clear obituary submitters' and requesters' emails after 90 days (#3243).")
    p.add_argument("--days", type=int, default=DEFAULT_DAYS, help=f"retention in days (default {DEFAULT_DAYS})")
    p.add_argument("--dry-run", action="store_true", help="count the rows that would be cleared; change nothing")
    p.add_argument("--database-url", default=None,
                   help="PostgreSQL URL of the API's database (default: NEON_DATABASE_URL_DEV, NEON_DATABASE_URL, "
                        "DATABASE_URL, first one set)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    url = resolve_database_url(args.database_url)
    if not url:
        logger.error("No database: pass --database-url or set one of {}", ", ".join(URL_ENV_NAMES))
        return 2
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if not url.startswith("postgresql"):
        logger.error("This job runs against the API's PostgreSQL database; got {}", urlparse(url).scheme or "no scheme")
        return 2
    import psycopg2

    target = describe_target(url)
    logger.info("obituary retention: {} days, {} on {}", args.days, "dry run" if args.dry_run else "clearing", target)
    conn = psycopg2.connect(url)
    try:
        counts = clear_expired_emails(conn, days=args.days, dry_run=args.dry_run)
    except psycopg2.errors.UndefinedTable:
        logger.error("No obituary tables on {}: is this the API's database?", target)
        return 1
    finally:
        conn.close()
    verb = "would clear" if args.dry_run else "cleared"
    for table, n in counts.items():
        print(f"{verb} the email on {n} {table} row(s) older than {args.days} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
