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
import os
import threading
import time
from collections import deque
from collections.abc import Awaitable, Callable, Iterable
from contextlib import AbstractAsyncContextManager
from typing import Any, Generic, TypeVar
from urllib.parse import urlparse

from loguru import logger

_R = TypeVar("_R")

DEFAULT_SITE_POOL = 8
# auto never reads fewer at once than the fixed default (#4684)
MIN_AUTO_SITE_POOL = DEFAULT_SITE_POOL
MAX_AUTO_SITE_POOL = 32
DEFAULT_RESIZE_EVERY = 50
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
        self._active = 0
        self._room: asyncio.Condition | None = None
        self._hosts: dict[str, asyncio.Lock] = {}
        self._tasks: dict[str, asyncio.Task[_R]] = {}

    @property
    def pending(self) -> int:
        """Reads started and not yet taken by ``get``."""
        return len(self._tasks)

    def has(self, key: str) -> bool:
        return key in self._tasks

    def resize(self, size: int) -> None:
        """Change how many reads run at once (#4684); reads already running finish, new ones wait for room."""
        self.size = max(1, int(size))
        if self._room is not None:
            room = self._room

            async def _wake() -> None:
                async with room:
                    room.notify_all()

            try:
                asyncio.get_running_loop().create_task(_wake())
            except RuntimeError:  # no loop running: the next read sees the new size
                pass

    async def _run(self, url: str) -> _R:
        if self._room is None:
            self._room = asyncio.Condition()
        lock = self._hosts.setdefault(site_host(url) or url, asyncio.Lock())
        async with lock:
            async with self._room:
                await self._room.wait_for(lambda: self._active < self.size)
                self._active += 1
            try:
                return await self._read(url)
            finally:
                async with self._room:
                    self._active -= 1
                    self._room.notify_all()

    def prefetch(self, key: str, url: str, *, then: Callable[[str], None] | None = None) -> None:
        if key not in self._tasks:
            task = asyncio.get_running_loop().create_task(self._run(url))
            self._tasks[key] = task
            if then is not None:
                task.add_done_callback(lambda _task: then(key))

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


class SharedSiteReads(Generic[_R]):
    """One website pool kept open across every state of a website phase (#5176).

    Biggest-first order goes state by state inside a size band, and most states have a handful of places in a band. A
    pool per state sat mostly empty (median 5 places for 29 slots). This one runs on its own thread and event loop, so
    it goes on reading the next states' websites while the current state is worked through. Same reads, same limit of
    one request at a time per host.

    :meth:`wait_ready` gives the places whose reads have finished, in the order they finish: one site that takes two
    minutes must not hold up the places behind it.

    ``open_reader`` gives an async context manager whose value has ``read_site(url)``. It has the pool methods
    ``discover_channels`` uses (``get``, ``has``, ``pending``, ``size``, ``resize``).
    """

    LOOKAHEAD = 2  # unfinished reads started ahead, as a multiple of the pool size
    MAX_WAITING = 400  # finished reads nobody has taken yet; past this no new read starts

    def __init__(self, open_reader: Callable[[], AbstractAsyncContextManager[Any]], *, size: int) -> None:
        self._open_reader = open_reader
        self._size = max(1, int(size))
        self._ahead: deque[tuple[str, str]] = deque()
        self._taken: set[str] = set()
        self._unfinished: set[str] = set()
        self._finished: set[str] = set()  # guarded by _arrival
        self._arrival = threading.Condition()
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._pool: SiteReadPool[_R] | None = None
        self._stop: asyncio.Event | None = None
        self._thread = threading.Thread(target=self._serve, name="discover-site-reads", daemon=True)
        self._thread.start()
        self._ready.wait()
        if self._error is not None:
            raise RuntimeError("the website reader did not start") from self._error

    def _serve(self) -> None:
        try:
            asyncio.run(self._main())
        except BaseException as exc:  # noqa: BLE001 - handed to the thread that opened it
            self._error = exc
            logger.warning("Website reader stopped: {}", exc)
        finally:
            self._loop = None
            self._ready.set()
            with self._arrival:
                self._arrival.notify_all()

    async def _main(self) -> None:
        async with self._open_reader() as reader:
            self._loop = asyncio.get_running_loop()
            self._pool = SiteReadPool(reader.read_site, size=self._size)
            self._stop = asyncio.Event()
            self._ready.set()
            try:
                await self._stop.wait()
            finally:
                await self._pool.close()

    @property
    def size(self) -> int:
        return self._size

    @property
    def pending(self) -> int:
        return self._pool.pending if self._pool is not None else 0

    def has(self, key: str) -> bool:
        return self._pool is not None and self._pool.has(key)

    def _call(self, work: Callable[[], None]) -> None:
        loop = self._loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(work)

    def resize(self, size: int) -> None:
        self._size = max(1, int(size))
        self._call(lambda: self._pool.resize(self._size) if self._pool is not None else None)

    def _feed(self) -> None:
        pool = self._pool
        while (
            pool is not None
            and self._ahead
            and len(self._unfinished) < pool.size * self.LOOKAHEAD
            and len(self._finished) < self.MAX_WAITING
        ):
            key, url = self._ahead.popleft()
            if key in self._taken or pool.has(key):
                continue
            self._unfinished.add(key)
            pool.prefetch(key, url, then=self._arrived)

    def _arrived(self, key: str) -> None:
        self._unfinished.discard(key)
        with self._arrival:
            if key not in self._taken:
                self._finished.add(key)
            self._arrival.notify_all()
        self._feed()

    def wait_ready(self, *, at_least: int = 1, timeout: float = 5.0) -> set[str]:
        """Keys whose read has finished and wasn't handed out yet: waits for ``at_least`` of them, up to ``timeout``.

        Never returns empty while the reader runs and has reads left: it waits on for the first one.
        """
        deadline = time.monotonic() + timeout
        with self._arrival:
            while len(self._finished) < at_least:
                left = deadline - time.monotonic()
                if self._loop is None or (left <= 0 and self._finished):
                    break
                self._arrival.wait(timeout=max(0.05, min(left, 1.0)) if left > 0 else 1.0)
            keys, self._finished = self._finished, set()
        self._taken |= keys
        self._call(self._feed)
        return keys

    @property
    def running(self) -> bool:
        return self._loop is not None

    def queue(self, reads: Iterable[tuple[str, str]]) -> None:
        """Websites to read, ``(key, url)``, in the order their places will be worked through."""
        items = list(reads)

        def _add() -> None:
            self._ahead.extend(items)
            self._feed()

        self._call(_add)

    async def get(self, key: str, url: str) -> _R:
        """This place's read, waited for on the caller's own event loop."""

        async def _take() -> _R:
            pool = self._pool
            if pool is None:
                raise RuntimeError("the website reader is closed")
            self._taken.add(key)
            try:
                return await pool.get(key, url)
            finally:
                self._feed()

        loop = self._loop
        if loop is None or loop.is_closed():
            raise RuntimeError("the website reader is closed")
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(_take(), loop))

    def close(self) -> None:
        """Cancel the reads nobody took and stop the thread; their places stay in the queue."""
        self._ahead.clear()
        self._call(lambda: self._stop.set() if self._stop is not None else None)
        self._thread.join(timeout=30)
        if self._thread.is_alive():
            logger.warning("The website reader was still busy 30 s after it was told to stop")


def read_machine_resources() -> tuple[int, float, float]:
    """This machine's cores, 1-minute load average and available memory in GB (Linux ``/proc/meminfo``)."""
    cores = os.cpu_count() or 1
    try:
        load1 = os.getloadavg()[0]
    except (AttributeError, OSError):
        load1 = 0.0
    available_gb = 0.0
    try:
        with open("/proc/meminfo", encoding="ascii") as fh:
            for line in fh:
                if line.startswith("MemAvailable:"):
                    available_gb = int(line.split()[1]) / (1024 * 1024)
                    break
    except (OSError, ValueError, IndexError):
        available_gb = 0.0
    return cores, load1, available_gb


def auto_site_pool_size(
    *, cores: int, load1: float, available_gb: float
) -> tuple[int, str]:
    """Websites to read at once from free resources (#4684), between 8 and 32, and the reason in plain words.

    A read is mostly a wait on the network, so an idle machine can run many; the CPU headroom is measured against
    1.5 times the cores, so a machine at that load or above gets the floor, the fixed default of 8: a busy machine is
    busy with other jobs, and a read barely uses the CPU. Memory caps it at two reads per free GB (a failed read may
    fall back to a headless browser), but never below the floor. Unknown memory (0) does not cap it.
    """
    cores = max(1, int(cores))
    budget = cores * 1.5
    headroom = min(1.0, max(0.0, (budget - float(load1)) / budget))
    size = round(MAX_AUTO_SITE_POOL * headroom)
    if available_gb > 0:
        size = min(size, int(available_gb * 2))
    size = max(MIN_AUTO_SITE_POOL, min(MAX_AUTO_SITE_POOL, size))
    memory = (
        f"{available_gb:.1f} GB free" if available_gb > 0 else "free memory unknown"
    )
    return size, f"load {float(load1):.1f} on {cores} cores, {memory}"


def parse_site_pool(raw: str | int) -> int | None:
    """``--site-pool``: ``auto`` gives ``None`` (size from free resources, #4684); a number fixes it (0 = off)."""
    text = str(raw).strip().lower()
    if text == "auto":
        return None
    value = int(text)
    if value < 0:
        raise ValueError("--site-pool must be auto or 0 or more")
    return value


class SitePoolSizer:
    """Keeps an ``auto`` pool sized to free resources: sized at the start, re-checked every ``every`` places (#4684).

    A fixed size (a number on ``--site-pool``) never changes. ``note`` is the latest size and reason, for the
    ``Timing:`` line.
    """

    def __init__(
        self,
        fixed: int | None = None,
        *,
        every: int = DEFAULT_RESIZE_EVERY,
        probe: Callable[[], tuple[int, float, float]] = read_machine_resources,
        log: Callable[..., Any] | None = None,
    ) -> None:
        self.fixed = fixed
        self.every = max(1, int(every))
        self._probe = probe
        self._log = log or logger.info
        self._places = 0
        self.size, self.note = self._measure()

    @property
    def auto(self) -> bool:
        return self.fixed is None

    def _measure(self) -> tuple[int, str]:
        if self.fixed is not None:
            return self.fixed, f"pool {self.fixed}: fixed by --site-pool"
        try:
            cores, load1, available_gb = self._probe()
        except Exception as exc:  # noqa: BLE001 - a failed probe keeps the default size
            return (
                DEFAULT_SITE_POOL,
                f"pool {DEFAULT_SITE_POOL}: resources unreadable ({exc})",
            )
        size, reason = auto_site_pool_size(
            cores=cores, load1=load1, available_gb=available_gb
        )
        return size, f"pool {size}: {reason}"

    def place_done(self, pool: SiteReadPool[Any] | None) -> int | None:
        """Count one place; every ``every`` places an auto pool is re-measured. Returns the new size if it changed."""
        self._places += 1
        if not self.auto or pool is None or self._places % self.every:
            return None
        size, note = self._measure()
        self.note = note
        if size == pool.size:
            return None
        self._log("Website reads at once: {} -> {} ({})", pool.size, size, note)
        pool.resize(size)
        self.size = size
        return size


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
        self.pool_note = ""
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
            + (f"; {self.pool_note}" if self.pool_note else "")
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
