"""Clear report "errors" that were never report failures (#1570).

Until #1570 the transcript-policy pipeline stamped two messages into the report error columns of
``bronze.bronze_event_youtube`` for reports that were never attempted:

- ``No Part 2 report markdown produced (Part 1 JSON-only run)``: a Part 1-only run asks for no report.
- ``Skipped Part 2 — Part 1 JSON invalid``: the analysis failed, and its own error column already says so.

They filled the Batch Job Status "Report errors" groups with ~11k rows. This clears exactly those two
messages (nothing else) from ``policy_report_error`` and ``policy_report_full_error``.
Dry run by default; ``--apply`` writes.

    python -m llm.gemini.clear_report_error_noise            # counts only
    python -m llm.gemini.clear_report_error_noise --apply
"""

from __future__ import annotations

import argparse
from typing import Dict

from loguru import logger

NOISE_MESSAGES: tuple[str, ...] = (
    "No Part 2 report markdown produced (Part 1 JSON-only run)",
    "Skipped Part 2 — Part 1 JSON invalid",
)
REPORT_ERROR_COLUMNS: tuple[str, ...] = ("policy_report_error", "policy_report_full_error")


def clear_report_error_noise(conn, *, apply: bool) -> Dict[str, int]:
    """Count (and with ``apply`` clear) the noise messages per column. Returns ``{column: rows}``."""
    out: Dict[str, int] = {}
    with conn.cursor() as cur:
        for col in REPORT_ERROR_COLUMNS:  # column names come only from the constant above
            where = f"btrim({col}) = ANY(%s)"
            if apply:
                cur.execute(
                    f"UPDATE bronze.bronze_event_youtube SET {col} = NULL WHERE {where}",
                    (list(NOISE_MESSAGES),),
                )
                out[col] = cur.rowcount
            else:
                cur.execute(
                    f"SELECT COUNT(*) FROM bronze.bronze_event_youtube WHERE {where}",
                    (list(NOISE_MESSAGES),),
                )
                out[col] = int(cur.fetchone()[0])
    if apply:
        conn.commit()
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Write the change (default: count only)")
    parser.add_argument("--database-url", default="", help="Warehouse DSN (default: the pipeline's own resolution)")
    args = parser.parse_args(argv)

    import psycopg2

    from llm.gemini.persist_policy_analysis_bronze import database_url

    conn = psycopg2.connect(database_url(args.database_url or None))
    try:
        counts = clear_report_error_noise(conn, apply=args.apply)
    finally:
        conn.close()
    for col, n in counts.items():
        logger.info("{}: {:,} row(s) {}", col, n, "cleared" if args.apply else "would be cleared")
    if args.apply:
        logger.success("Cleared {:,} noise report error(s)", sum(counts.values()))
    else:
        logger.info("Dry run. Re-run with --apply to write.")


if __name__ == "__main__":
    main()
