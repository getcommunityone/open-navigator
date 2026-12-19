"""Read the websites in one Discover ``todo`` batch and write its ``done`` rows (#4687).

The worker half of :mod:`scrapers.youtube.discover_offload`. It runs wherever the batch file is (Azure, or this
machine for a timed sample) and needs no database: it reads ``todo/<batch>.jsonl``, reads each government website
with the same reader Discover uses (:meth:`YouTubeChannelDiscovery.read_site`), and writes ``done/<batch>.jsonl``
for ``discover_offload import``.

The scraping rules are the reader's own: the ``open-navigator`` user agent, one read at a time per host
(:class:`SiteReadPool`), and a ``403``, ``429`` or bot check ends that site's read with no retry by another route.
The worker never contacts YouTube: it only reads government sites, and the VPN guard still refuses any YouTube URL.
In Azure, turn the home-line retry off (``OPEN_NAVIGATOR_DIRECT_FALLBACK=0``): there is no home line there.

A row whose lease has already run out is skipped, because this machine may already be reading that host again.

CLI::

    python -m scrapers.youtube.discover_offload_worker --todo todo/batch-001.jsonl --done done/batch-001.jsonl
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.discovery.browser_block import BLOCKED_PREFIX
from scrapers.youtube.discover_offload import (
    _parse_iso_utc,
    _utc_now,
    _valid_youtube_links,
)
from scrapers.youtube.discover_speed import SiteReadPool

DEFAULT_POOL = 8
DEFAULT_SITE_TIMEOUT_SECONDS = 300.0

SiteReader = Callable[[str], Awaitable[Any]]


class _LeaseRanOut(Exception):
    """The row's lease passed before its read could start, so this machine may be reading that host again."""


def outcome_for(status: str, links: list[str]) -> str:
    """The ``done`` outcome for one finished read: the reader's status, and whether it found YouTube links."""
    status = (status or "").strip()
    if not status:
        return "ok" if links else "no_links"
    if status.startswith(BLOCKED_PREFIX):
        reason = status[len(BLOCKED_PREFIX) :]
        if reason == "http_403":
            return "blocked_403"
        if reason == "http_429":
            return "rate_limited_429"
        return "bot_check"
    return "error"


def read_todo_jsonl(path: Path) -> list[dict[str, Any]]:
    """The batch's rows; a line that isn't a JSON object is logged and skipped."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping invalid JSON at {}:{}", path, lineno)
                continue
            if (
                isinstance(rec, dict)
                and rec.get("jurisdiction_id")
                and rec.get("website_url")
            ):
                rows.append(rec)
    return rows


@dataclass
class WorkerStats:
    read: int = 0
    skipped_expired: int = 0
    outcomes: Counter = field(default_factory=Counter)
    seconds: list[float] = field(default_factory=list)

    def summary(self) -> str:
        secs = sorted(self.seconds)
        median = secs[len(secs) // 2] if secs else 0.0
        parts = ", ".join(f"{k} {v}" for k, v in sorted(self.outcomes.items()))
        return f"{self.read} read, {self.skipped_expired} skipped (lease ran out); median {median:.1f} s a site; {parts}"


async def run_worker(
    rows: Iterable[Mapping[str, Any]],
    read: SiteReader,
    *,
    pool_size: int = DEFAULT_POOL,
    site_timeout: float = DEFAULT_SITE_TIMEOUT_SECONDS,
    now: Callable[[], datetime] | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> tuple[list[dict[str, Any]], WorkerStats]:
    """Read every site in ``rows`` with ``read(url)`` and return the ``done`` rows, in the batch's order."""
    stats = WorkerStats()
    clock_now = now or (lambda: _utc_now())

    leases: dict[str, datetime] = {}

    async def timed_read(url: str) -> tuple[Any, BaseException | None, float]:
        # Checked again when the read starts: a long batch can outlast a lease while the place waits for a slot.
        lease = leases.get(url)
        if lease is not None and lease <= clock_now():
            return None, _LeaseRanOut(url), 0.0
        # The timeout and the clock start when the read starts, not while the place waits for a pool slot or its host.
        begun = clock()
        try:
            site = await asyncio.wait_for(read(url), timeout=site_timeout)
            return site, None, clock() - begun
        except Exception as exc:  # noqa: BLE001 - one site's failure is that site's outcome, not the batch's
            return None, exc, clock() - begun

    pool: SiteReadPool[tuple[Any, BaseException | None, float]] = SiteReadPool(
        timed_read, size=pool_size
    )
    todo = [dict(r) for r in rows]
    started_at = clock_now()
    live: list[dict[str, Any]] = []
    for row in todo:
        lease = _parse_iso_utc(row.get("lease_until"))
        if lease is not None and lease <= started_at:
            stats.skipped_expired += 1
            continue
        live.append(row)
        if lease is not None:
            url = str(row["website_url"])
            leases[url] = min(lease, leases.get(url, lease))

    async def one(index: int, row: dict[str, Any]) -> dict[str, Any] | None:
        url = str(row["website_url"])
        links: list[str] = []
        embeds: list[str] = []
        site, exc, elapsed = await pool.get(f"{index}", url)
        if isinstance(exc, _LeaseRanOut):
            stats.skipped_expired += 1
            return None
        if isinstance(exc, TimeoutError):
            outcome = "timeout"
        elif exc is not None:
            logger.warning("Site read failed for {}: {!r}", url, exc)
            outcome = "error"
        else:
            links = _valid_youtube_links(getattr(site, "channels", []) or [])
            embeds = [
                str(v) for v in (getattr(site, "embedded_video_ids", []) or []) if v
            ]
            outcome = outcome_for(str(getattr(site, "status", "") or ""), links)
        stats.read += 1
        stats.outcomes[outcome] += 1
        stats.seconds.append(elapsed)
        return {
            "jurisdiction_id": str(row.get("jurisdiction_id") or ""),
            "entity": str(row.get("entity") or ""),
            "state_code": str(row.get("state_code") or ""),
            "geoid": str(row.get("geoid") or ""),
            "youtube_links": links,
            "embedded_video_ids": embeds,
            "outcome": outcome,
            "read_at": clock_now().isoformat(),
            "seconds": round(elapsed, 1),
        }

    try:
        done = await asyncio.gather(*(one(i, r) for i, r in enumerate(live)))
    finally:
        await pool.close()
    return [d for d in done if d is not None], stats


def write_done_jsonl(rows: Iterable[Mapping[str, Any]], path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(dict(row), sort_keys=True) + "\n")
            count += 1
    return count


async def _read_with_discovery(
    urls_rows: list[dict[str, Any]], pool_size: int, site_timeout: float
):
    from scrapers.youtube.youtube_channel_discovery import YouTubeChannelDiscovery

    discovery = YouTubeChannelDiscovery()
    try:
        return await run_worker(
            urls_rows,
            discovery.read_site,
            pool_size=pool_size,
            site_timeout=site_timeout,
        )
    finally:
        closer = getattr(discovery, "aclose", None) or getattr(discovery, "close", None)
        if closer is not None:
            result = closer()
            if asyncio.iscoroutine(result):
                await result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m scrapers.youtube.discover_offload_worker",
        description="Read the websites in a Discover todo batch and write its done rows (#4687).",
    )
    parser.add_argument(
        "--todo",
        type=Path,
        required=True,
        help="todo/<batch>.jsonl from discover_offload export",
    )
    parser.add_argument(
        "--done", type=Path, required=True, help="where to write done/<batch>.jsonl"
    )
    parser.add_argument(
        "--pool",
        type=int,
        default=DEFAULT_POOL,
        help="sites read at once (one per host)",
    )
    parser.add_argument(
        "--site-timeout",
        type=float,
        default=DEFAULT_SITE_TIMEOUT_SECONDS,
        help="seconds before a site is a timeout",
    )
    args = parser.parse_args(argv)

    rows = read_todo_jsonl(args.todo)
    logger.info("Read {:,} place(s) from {}", len(rows), args.todo)
    started = time.monotonic()
    done, stats = asyncio.run(_read_with_discovery(rows, args.pool, args.site_timeout))
    wall = time.monotonic() - started
    written = write_done_jsonl(done, args.done)
    rate = (stats.read / wall * 3600.0) if wall > 0 else 0.0
    logger.success(
        "Wrote {:,} done row(s) to {} in {:.0f} s ({:.0f} places/h at pool {}): {}",
        written,
        args.done,
        wall,
        rate,
        args.pool,
        stats.summary(),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
