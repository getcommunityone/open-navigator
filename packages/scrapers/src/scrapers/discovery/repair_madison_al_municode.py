"""Re-key Madison, Alabama's Municode portal off Madison, Missouri (#4439).

Dry-run by default. Local warehouse only (the survey DSN helper), never Neon.

Usage::

    python -m scrapers.discovery.repair_madison_al_municode
    python -m scrapers.discovery.repair_madison_al_municode --apply
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Sequence

from loguru import logger

SQL_PATH = Path(__file__).resolve().parent / "sql" / "repair_madison_al_municode_4439.sql"
PORTAL_LIKE = "%://madison-al.municodemeetings.com%"
MO_ID = "madison_2945470"


def preview(cur: Any) -> list[tuple[Any, ...]]:
    cur.execute(
        "SELECT jurisdiction_id, state_code, platform, url, found_on "
        "FROM bronze.bronze_jurisdiction_meeting_source "
        "WHERE url ILIKE %s ORDER BY jurisdiction_id",
        (PORTAL_LIKE,),
    )
    return list(cur.fetchall())


def meeting_preview(cur: Any) -> list[tuple[Any, ...]]:
    cur.execute(
        "SELECT jurisdiction_id, state_code, count(*) "
        "FROM bronze.bronze_platform_meeting "
        "WHERE portal ILIKE 'madison-al.municodemeetings.com%' "
        "GROUP BY 1, 2 ORDER BY 1",
    )
    return list(cur.fetchall())


def apply(conn: Any) -> None:
    sql = SQL_PATH.read_text()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    from scrapers.discovery.survey_meeting_sources import warehouse_dsn

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="write the repair; default is preview only")
    parser.add_argument("--dsn", help="warehouse DSN (default: the local warehouse)")
    args = parser.parse_args(argv)

    conn = psycopg2.connect(args.dsn or warehouse_dsn())
    try:
        with conn.cursor() as cur:
            sources = preview(cur)
            meetings = meeting_preview(cur)
        logger.info("meeting sources for madison-al: {}", sources or "(none)")
        logger.info("platform meetings for madison-al: {}", meetings or "(none)")
        wrong = [r for r in sources if r[0] == MO_ID]
        if not wrong and all((r[1] or "").upper() == "AL" for r in sources):
            logger.success("already correct; nothing to do")
            return 0
        if not args.apply:
            logger.info("dry run; pass --apply to re-key Missouri rows onto Madison, AL")
            return 0
        apply(conn)
        with conn.cursor() as cur:
            logger.success("after apply, sources: {}", preview(cur) or "(none)")
            logger.success("after apply, meetings: {}", meeting_preview(cur) or "(none)")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
