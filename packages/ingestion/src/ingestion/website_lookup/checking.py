"""Run the checks for a batch's pending answers (#2766)."""

from __future__ import annotations

import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

from loguru import logger

from ingestion.website_lookup import store
from ingestion.website_lookup.verify import Checker, shared_hosts

MAX_HOSTS = 8
"""How many hosts are checked at once. Each host still gets one request at a time (#3226)."""


def _host(url: str | None) -> str:
    """The host an answer's URL points at, without ``www.``; empty for no URL."""
    host = (urlsplit(url).hostname or "") if url else ""
    return host.lower().removeprefix("www.")


def _check_host(rows: list[tuple], shared: set[str], dsn: str | None) -> int:
    """Check one host's answers in order through one Checker, saving each result as it comes."""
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
    return n


def run_checks(
    batch_no: int, statuses: tuple[str, ...] = ("pending",), dsn: str | None = None
) -> int:
    """Check the latest answers of a batch that sit in ``statuses``; returns how many were checked.

    Answers are grouped by host. Up to ``MAX_HOSTS`` hosts are checked at once, and each host's
    answers go through its own ``Checker`` one after another, so no site gets two requests at once
    and the per-host gap still holds (AGENTS.md, Scraping; #3226).
    """
    with store.connect(dsn) as conn:
        rows = store.pending_answers(conn, batch_no, statuses)
        shared = shared_hosts(store.latest_urls(conn))
    by_host: dict[str, list[tuple]] = defaultdict(list)
    for row in rows:
        by_host[_host(row[2])].append(row)
    n = 0
    if by_host:
        workers = min(MAX_HOSTS, len(by_host))
        with ThreadPoolExecutor(
            max_workers=workers, thread_name_prefix="lookup-check"
        ) as pool:
            futures = [
                pool.submit(_check_host, group, shared, dsn)
                for group in by_host.values()
            ]
            for fut in as_completed(futures):
                n += fut.result()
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
