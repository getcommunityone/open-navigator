"""Speed parts of the Discover stage (#4586): a website-read pool, malformed-URL skip, batched loads, timing summary.

Measured before #4586 (``data/cache/batch_jobs/launch_discover_*.log``): 33 to 90 places an hour, with the guessed
handles and the one-at-a-time website reads taking 88% of the 12-16 run, and each found channel paying about 40 s to
start a loader process. Every piece here is local and free; the scraping rules in ``AGENTS.md`` still hold:

- :class:`SiteReadPool` reads several places' websites at once, but never more than one request in flight per host.
  The read itself is unchanged (same client, user agent, VPN guard and one home-line retry).
- :func:`is_malformed_website_url` skips a ``website_url`` that can't be a web address (street text, no dot in the
  host) without a request.
- :class:`FoundBatch` loads found channels in batches and runs each place's "checked" stamps only after its load
  succeeded, so a stop never loses a channel (#4108).
- :class:`DiscoverTimer` logs places per hour and the seconds each phase took, every 50 places.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, Generic, TypeVar
from urllib.parse import urlparse

from loguru import logger

_R = TypeVar("_R")

DEFAULT_SITE_POOL = 8
DEFAULT_LOAD_BATCH_ROWS = 10
DEFAULT_LOAD_BATCH_SECONDS = 300.0
DEFAULT_TIMING_EVERY = 50


def site_host(url: str) -> str:
    """Lower-case host of ``url`` without ``www.``; a bare ``example.gov`` counts as a host."""
    text = (url or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = f"http://{text}"
    try:
        host = (urlparse(text).hostname or "").lower()
    except ValueError:
        return ""
    return host.removeprefix("www.")


_YOUTUBE_HOSTS = ("youtube.com", "youtu.be")


def is_youtube_url(url: str) -> bool:
    """True when ``url`` is on youtube.com or youtu.be; such a "website" is read in the loop, not the pool (#4586).

    youtube.com requests stay one at a time; the pool would read it beside the loop's handle and channel checks.
    """
    host = site_host(url)
    return any(host == h or host.endswith(f".{h}") for h in _YOUTUBE_HOSTS)


def is_malformed_website_url(url: str) -> bool:
    """True when a non-empty ``website_url`` can't be a web address: it holds spaces, or its host has no dot.

    On 2026-12-18 two places had street text in ``website_url`` ("... lee st"), and each cost 56 s of failed
    lookups. An empty value is "no website", not malformed.
    """
    text = (url or "").strip()
    if not text:
        return False
    if any(ch.isspace() for ch in text):
        return True
    host = site_host(text)
    return not host or "." not in host or host.startswith(".") or host.endswith(".")


class SiteReadPool(Generic[_R]):
    """Run ``read(url)`` for several places at once, at most ``size`` at a time and one at a time per host.

    A read waits for its host's lock before it takes a pool slot, so two places on the same host (a county and its
    seat on one portal, districts on a shared state site) are read one after the other. ``get`` returns a read
    started earlier by ``prefetch``, or starts it. A read that raised is dropped, so the next ``get`` reads again
    (after a VPN wait, say).
    """

    def __init__(
        self, read: Callable[[str], Awaitable[_R]], *, size: int = DEFAULT_SITE_POOL
    ) -> None:
        self.size = max(1, int(size))
        self._read = read
        self._slots: asyncio.Semaphore | None = None
        self._hosts: dict[str, asyncio.Lock] = {}
        self._tasks: dict[str, asyncio.Task[_R]] = {}

    @property
    def pending(self) -> int:
        """Reads started and not yet taken by ``get``."""
        return len(self._tasks)

    def has(self, key: str) -> bool:
        return key in self._tasks

    async def _run(self, url: str) -> _R:
        if self._slots is None:
            self._slots = asyncio.Semaphore(self.size)
        lock = self._hosts.setdefault(site_host(url) or url, asyncio.Lock())
        async with lock, self._slots:
            return await self._read(url)

    def prefetch(self, key: str, url: str) -> None:
        if key not in self._tasks:
            self._tasks[key] = asyncio.get_running_loop().create_task(self._run(url))

    async def get(self, key: str, url: str) -> _R:
        task = self._tasks.pop(key, None)
        if task is None:
            task = asyncio.get_running_loop().create_task(self._run(url))
        return await task

    async def close(self) -> None:
        """Cancel the reads nobody took; their places weren't reached, so nothing is stamped for them."""
        tasks = list(self._tasks.values())
        self._tasks.clear()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


LoadResult = bool | Iterable[str]


class FoundBatch:
    """Found channels waiting for one loader call; each place's stamps run only once its channel is loaded (#4108).

    ``load(results)`` returns ``True`` (all loaded), ``False`` (none), or the jurisdiction ids it loaded. A batch is
    loaded when it holds ``max_rows`` places, when its oldest place has waited ``max_wait_seconds`` (checked by
    :meth:`flush_if_due` after every place, so the dashboard clock moves at least that often), at the end of a state,
    and on exit. A place whose load failed stays in the queue for the next run.

    ``add`` never loads: the caller checks :meth:`due` and runs :meth:`flush` off the event loop
    (``asyncio.to_thread``), so website reads in flight keep going while a batch loads.
    """

    def __init__(
        self,
        load: Callable[[list[dict[str, Any]]], LoadResult],
        *,
        max_rows: int = DEFAULT_LOAD_BATCH_ROWS,
        max_wait_seconds: float = DEFAULT_LOAD_BATCH_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._load = load
        self.max_rows = max(1, int(max_rows))
        self.max_wait_seconds = max(0.0, float(max_wait_seconds))
        self._clock = clock
        self._pending: list[
            tuple[dict[str, Any], dict[str, Any], Callable[[], None]]
        ] = []
        self._first_at: float | None = None
        self.loaded = 0
        self.failed = 0
        self.calls = 0
        self.load_seconds = 0.0

    def __len__(self) -> int:
        return len(self._pending)

    def add(
        self, row: dict[str, Any], result: dict[str, Any], then: Callable[[], None]
    ) -> None:
        if not self._pending:
            self._first_at = self._clock()
        self._pending.append((row, result, then))

    def due(self) -> bool:
        if not self._pending:
            return False
        if len(self._pending) >= self.max_rows:
            return True
        return (
            self._first_at is not None
            and self._clock() - self._first_at >= self.max_wait_seconds
        )

    def flush_if_due(self) -> int:
        return self.flush() if self.due() else 0

    def flush(self) -> int:
        """Load every waiting place; run the stamps of those loaded. Returns how many were loaded."""
        if not self._pending:
            return 0
        items, self._pending, self._first_at = self._pending, [], None
        started = self._clock()
        try:
            outcome = self._load([result for _row, result, _then in items])
        except Exception as exc:  # noqa: BLE001 - the places stay in the queue
            logger.warning("Loading {} found channel(s) failed: {}", len(items), exc)
            outcome = False
        self.calls += 1
        self.load_seconds += max(0.0, self._clock() - started)
        if isinstance(outcome, bool):
            loaded_ids: set[str] | None = None
            all_loaded = outcome
        else:
            loaded_ids = {str(j) for j in outcome}
            all_loaded = False
        count = 0
        for row, result, then in items:
            jid = str(result.get("jurisdiction_id") or row.get("jurisdiction_id") or "")
            if all_loaded or (loaded_ids is not None and jid in loaded_ids):
                count += 1
                try:
                    then()
                except Exception as exc:  # noqa: BLE001 - bookkeeping never stops discovery
                    logger.warning(
                        "Discover progress not recorded for {}: {}", jid, exc
                    )
            else:
                logger.warning(
                    "Load for {} did not finish; the place stays in the queue for the next run",
                    row.get("county_name") or jid,
                )
        self.loaded += count
        self.failed += len(items) - count
        return count


class DiscoverTimer:
    """Places per hour and seconds per phase, logged every ``every`` places (#4586)."""

    PHASES: tuple[str, ...] = (
        "site_wait",
        "site_read",
        "site_links",
        "handles",
        "api",
        "load",
    )

    def __init__(
        self,
        *,
        every: int = DEFAULT_TIMING_EVERY,
        clock: Callable[[], float] = time.monotonic,
        log: Callable[..., Any] | None = None,
    ) -> None:
        self.every = max(1, int(every))
        self._clock = clock
        self._log = log or logger.info
        self.places = 0
        self.malformed_urls = 0
        self._window_start = clock()
        self._window_places = 0
        self._window: dict[str, float] = dict.fromkeys(self.PHASES, 0.0)

    def add(self, phase: str, seconds: float) -> None:
        self._window[phase] = self._window.get(phase, 0.0) + max(
            0.0, float(seconds or 0.0)
        )

    def add_all(self, phases: dict[str, float] | None) -> None:
        for phase, seconds in (phases or {}).items():
            self.add(phase, seconds)

    def summary(self) -> str:
        elapsed = max(1e-9, self._clock() - self._window_start)
        n = max(1, self._window_places)
        per_hour = self._window_places * 3600.0 / elapsed
        parts = ", ".join(
            f"{p} {self._window.get(p, 0.0) / n:.1f}" for p in self.PHASES
        )
        return (
            f"Timing: {self._window_places} places in {elapsed:,.0f} s ({per_hour:,.0f} places/h); "
            f"seconds per place: {parts}; malformed website URLs skipped so far: {self.malformed_urls}"
        )

    def place_done(self) -> str | None:
        """Count one place; every ``every`` places log and return the summary line, then start a new window."""
        self.places += 1
        self._window_places += 1
        if self._window_places < self.every:
            return None
        line = self.summary()
        self._log(line)
        self._window_start = self._clock()
        self._window_places = 0
        self._window = dict.fromkeys(self.PHASES, 0.0)
        return line
