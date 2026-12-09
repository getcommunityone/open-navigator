"""Run the checks for a batch's pending answers (#2766)."""

from __future__ import annotations

import threading

from loguru import logger

from ingestion.website_lookup import store
from ingestion.website_lookup.verify import Checker, shared_hosts


def run_checks(
    batch_no: int, statuses: tuple[str, ...] = ("pending",), dsn: str | None = None
) -> int:
    """Check the latest answers of a batch that sit in ``statuses``; returns how many were checked."""
    with store.connect(dsn) as conn:
        rows = store.pending_answers(conn, batch_no, statuses)
        shared = shared_hosts(store.latest_urls(conn))
    checker = Checker()
    n = 0
    try:
        for answer_id, jid, url, name in rows:
            res = checker.check(url, name or "", shared)
            with store.connect(dsn) as conn:
                store.save_check(
                    conn,
                    answer_id,
                    res.status,
                    res.detail,
                    res.http_status,
                    res.final_url,
                    res.page_title,
                    res.page_excerpt,
                )
            n += 1
            logger.info("{} {} -> {}", jid, url, res.status)
    finally:
        checker.close()
    logger.success("Batch {}: checked {} answers", batch_no, n)
    return n


_running: set[int] = set()
_lock = threading.Lock()


def is_running(batch_no: int) -> bool:
    with _lock:
        return batch_no in _running


def run_checks_guarded(
    batch_no: int, statuses: tuple[str, ...] = ("pending",), dsn: str | None = None
) -> None:
    """Run the checks unless this batch is already being checked (for FastAPI background tasks)."""
    with _lock:
        if batch_no in _running:
            return
        _running.add(batch_no)
    try:
        run_checks(batch_no, statuses, dsn)
    except Exception:  # noqa: BLE001
        logger.exception("checks failed for batch {}", batch_no)
    finally:
        with _lock:
            _running.discard(batch_no)
