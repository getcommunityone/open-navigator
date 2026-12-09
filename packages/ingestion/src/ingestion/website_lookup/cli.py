"""CLI for the Google lookup batches (#2766): build batches, import a paste, run checks.

``python -m ingestion.website_lookup.cli --build-batches``. The review screen is the admin page
``/admin/website-lookup`` (API: ``api/routes/website_lookup.py``). Nothing here fetches Google.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from loguru import logger

from ingestion.website_lookup import store
from ingestion.website_lookup.checking import run_checks


def import_paste(path: Path, batch_no: int) -> int:
    with store.connect() as conn:
        store.ensure_tables(conn)
        n = store.submit(conn, batch_no, path.read_text(encoding="utf-8"))
    logger.success("Imported {} answers from {} into batch {}", n, path.name, batch_no)
    return n


def print_review_queue(limit: int | None) -> int:
    """JSONL on stdout, one answer per line; logs go to stderr only."""
    with store.connect() as conn:
        store.ensure_tables(conn)
        rows = store.review_queue(conn, limit)
    for r in rows:
        sys.stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
    logger.info("{} answers waiting for review", len(rows))
    return len(rows)


def apply_review(path: Path) -> dict[str, int]:
    rows, bad = store.parse_review_lines(path.read_text(encoding="utf-8"))
    for msg in bad:
        logger.warning("skipped {}", msg)
    with store.connect() as conn:
        store.ensure_tables(conn)
        counts = store.apply_reviews(conn, rows)
    counts["invalid_lines"] = len(bad)
    logger.success("Review applied: {}", counts)
    print(json.dumps(counts))
    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--build-batches",
        action="store_true",
        help="add batches for places in none yet",
    )
    ap.add_argument(
        "--rebuild-batches",
        action="store_true",
        help="same as --build-batches (never renumbers)",
    )
    ap.add_argument(
        "--import-paste", type=Path, help="file of id,website lines to submit"
    )
    ap.add_argument("--batch", type=int, help="batch number for --import-paste")
    ap.add_argument(
        "--check", type=int, help="run pending checks for this batch and exit"
    )
    ap.add_argument(
        "--review-queue",
        action="store_true",
        help="print JSONL of checked answers with no review yet",
    )
    ap.add_argument("--limit", type=int, help="most rows for --review-queue")
    ap.add_argument(
        "--apply-review",
        type=Path,
        help="JSONL of {jurisdiction_id, verdict, reason}; the owner's verdicts are kept",
    )
    args = ap.parse_args()
    logger.remove()
    logger.add(sys.stderr)
    if args.review_queue:
        print_review_queue(args.limit)
        return
    if args.apply_review:
        apply_review(args.apply_review)
        return
    if args.build_batches or args.rebuild_batches:
        with store.connect() as conn:
            store.build_batches(conn)
    if args.import_paste:
        if not args.batch:
            ap.error("--import-paste needs --batch")
        import_paste(args.import_paste, args.batch)
    if args.check:
        run_checks(args.check)
    if not (
        args.build_batches or args.rebuild_batches or args.import_paste or args.check
    ):
        ap.print_help()


if __name__ == "__main__":
    main()
