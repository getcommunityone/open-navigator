"""CLI for the Google lookup batches (#2766): build batches, import a paste, run checks.

``python -m ingestion.website_lookup.cli --build-batches``. The review screen is the admin page
``/admin/website-lookup`` (API: ``api/routes/website_lookup.py``). Nothing here fetches Google.
"""

from __future__ import annotations

import argparse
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
    args = ap.parse_args()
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
