"""The nightly read of the portals that are due (``python -m scrapers.platforms.run --due``, #5725).

The list is :func:`scrapers.platforms.discover.due_targets`. This module reads it as politely as every other run (one
request at a time per host, a refused host stops) and adds what a night with nobody watching needs:

- no new portal after ``max_minutes``; those already started finish;
- a platform that refused 5 portals in a row, or 10 in all, gets no new ones tonight; the others go on;
- a host that refused is not asked for its other portals, so none is written down as refused without being asked;
- at most 4 CivicPlus portals at once: one vendor runs them, and it answered 429 to 16-at-once reads;
- a network that is down writes nothing: a portal that answered last time is written down as ``error`` only once another
  portal has answered since. 25 such failures in a row stop the run.

Writing is the caller's (``write_one``), so a dry run passes none.
"""

from __future__ import annotations

import asyncio
import time
from collections import Counter
from collections.abc import Awaitable, Callable, Container, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from loguru import logger

from scrapers.platforms.discover import DUE_GROUPS, SHARED_HOST_PLATFORMS, PortalTarget
from scrapers.platforms.model import PortalResult
from scrapers.platforms.public_portals import BOARD_NOTE

#: Days back a ``--due`` read looks unless ``--since`` says otherwise, so newly posted minutes are found.
SINCE_DAYS = 45
#: Most portals of one platform read at once, where that is fewer than the run's concurrency.
PLATFORM_AT_ONCE: dict[str, int] = {"civicplus_agenda_center": 4}
#: This many portals that answered last time, failing one after another, mean our network and not their sites.
STOP_AFTER_ERRORS = 25

_ANSWERED = ("ok", "empty")

#: ``(new meeting rows, new agenda links, new minutes links)`` a write added.
Added = tuple[int, int, int]


@dataclass
class DueRead:
    """What happened to the list."""

    results: list[PortalResult] = field(default_factory=list)  # the portals that answered or failed, in list order
    crashed: int = 0  # the reader raised: nothing written
    not_written: int = 0  # the warehouse refused the rows
    new_meetings: int = 0
    new_agenda_links: int = 0
    new_minutes_links: int = 0
    seconds_reading: Counter = field(default_factory=Counter)  # by platform, added up across portals
    platforms_stopped: list[str] = field(default_factory=list)
    network_down: bool = False
    out_of_time: bool = False


def spread(targets: Sequence[PortalTarget], n: int) -> list[PortalTarget]:
    """``n`` targets taken evenly from the whole list, for a timed sample that has the night's own mix."""
    if not 0 < n < len(targets):
        return list(targets)
    return [targets[i * len(targets) // n] for i in range(n)]


def keep_board_note(result: PortalResult, target: PortalTarget) -> None:
    """Leave a CivicPlus portal's "board names read" note as it was (#5716).

    A ``--due`` read sees only recent files, so it can't say that every board name has been read, and
    ``--missing-board`` skips a portal whose row says so.
    """
    if result.platform != "civicplus_agenda_center":
        return
    detail = (result.detail or "").replace(f" {BOARD_NOTE}", " named")
    if BOARD_NOTE in (target.held_detail or ""):
        detail = f"{detail}; earlier read {BOARD_NOTE}"
    result.detail = detail


async def read_due(
    targets: Sequence[PortalTarget],
    *,
    read_one: Callable[[PortalTarget], Awaitable[PortalResult]],
    write_one: Callable[[PortalResult, PortalTarget], Added] | None,
    host_of: Callable[[PortalTarget], str],
    stopped_hosts: Container[str],
    concurrency: int,
    refusals_in_a_row: int,
    refusals_in_all: int,
    max_minutes: float = 0,
    rejected: tuple[type[Exception], ...] = (),
    clock: Callable[[], float] = time.monotonic,
) -> DueRead:
    """Read ``targets`` in order, up to ``concurrency`` hosts at once. ``max_minutes`` 0 means no limit."""
    night = DueRead()
    deadline = clock() + max_minutes * 60 if max_minutes else None
    by_host: dict[str, list[int]] = {}
    for i, t in enumerate(targets):
        # x.gov and www.x.gov are one server, so one worker reads both.
        by_host.setdefault(host_of(t).removeprefix("www."), []).append(i)
    pending = list(by_host.values())
    busy: Counter[str] = Counter()
    free = asyncio.Condition()
    results: dict[int, PortalResult] = {}
    held_back: list[tuple[PortalResult, PortalTarget]] = []  # failures not yet written (see the module docstring)
    in_a_row: Counter[str] = Counter()
    in_all: Counter[str] = Counter()
    stopped: set[str] = set()

    def closed() -> bool:
        if deadline is not None and clock() >= deadline:
            night.out_of_time = True
        return night.out_of_time or night.network_down

    async def take() -> tuple[list[int], str] | None:
        """The next host's portals, passing over a platform that has its share in flight."""
        async with free:
            while pending and not closed():
                for n, group in enumerate(pending):
                    platform = targets[group[0]].platform
                    if busy[platform] < PLATFORM_AT_ONCE.get(platform, concurrency):
                        busy[platform] += 1
                        return pending.pop(n), platform
                await free.wait()
            return None

    def write(res: PortalResult, t: PortalTarget) -> None:
        if write_one is None:
            return
        try:
            meetings, agendas, minutes = write_one(res, t)
        except rejected as exc:
            night.not_written += 1
            logger.error("{} {}: the warehouse refused the rows ({})", t.platform, t.portal, type(exc).__name__)
            return
        night.new_meetings += meetings
        night.new_agenda_links += agendas
        night.new_minutes_links += minutes

    def write_held_back() -> None:
        for res, t in held_back:
            write(res, t)
        held_back.clear()

    def count_refusal(platform: str) -> None:
        in_a_row[platform] += 1
        in_all[platform] += 1
        if platform in SHARED_HOST_PLATFORMS:
            stopped.add(platform)
            logger.warning("{}: refused, and every portal is on that host; asking no more of it tonight", platform)
        elif platform not in stopped and (in_a_row[platform] >= refusals_in_a_row or in_all[platform] >= refusals_in_all):
            stopped.add(platform)
            logger.warning("{}: {} portals refused, {} of them in a row; starting no more of this platform tonight",
                           platform, in_all[platform], in_a_row[platform])

    async def read_group(group: list[int]) -> None:
        for i in group:
            t = targets[i]
            if closed():
                return
            if t.platform in stopped:
                continue
            if host_of(t) in stopped_hosts:
                if t.platform in SHARED_HOST_PLATFORMS:
                    stopped.add(t.platform)
                return  # not asked, so nothing is written
            started = clock()
            try:
                res = await read_one(t)
            except Exception as exc:  # noqa: BLE001 - one page a reader can't take must not end the night
                night.crashed += 1
                logger.error("{} {}: the reader failed ({})", t.platform, t.portal, type(exc).__name__)
                continue
            finally:
                night.seconds_reading[t.platform] += clock() - started
            results[i] = res
            if res.status == "error" and t.held_status in _ANSWERED:
                held_back.append((res, t))
                if len(held_back) >= STOP_AFTER_ERRORS and not night.network_down:
                    night.network_down = True
                    logger.warning("{} portals that answered last time failed in a row; the network looks down. "
                                   "Starting no more, and not writing those failures.", len(held_back))
            else:
                if res.status != "error" and not night.network_down:
                    write_held_back()
                write(res, t)
            logger.info("[{}/{}] {} {}: {} ({} meetings)", len(results), len(targets), t.platform, t.portal,
                        res.status, len(res.meetings))
            if res.status == "blocked":
                count_refusal(t.platform)
                return  # the same site under its other name, or a shared host, isn't asked again
            if res.status in _ANSWERED and t.platform not in stopped:
                in_a_row[t.platform] = 0

    async def worker() -> None:
        while (taken := await take()) is not None:
            group, platform = taken
            try:
                await read_group(group)
            finally:
                async with free:
                    busy[platform] -= 1
                    free.notify_all()

    await asyncio.gather(*(worker() for _ in range(max(1, min(int(concurrency or 1), len(by_host))))))
    if night.network_down:
        held_back.clear()
    else:
        write_held_back()
    night.results = [results[i] for i in sorted(results)]
    night.platforms_stopped = sorted(stopped)
    return night


def due_summary(
    night: DueRead, *, listed: Sequence[PortalTarget], applied: bool, seconds: float,
    waiting: Sequence[PortalTarget] = (), platforms_waiting: Sequence[str] = (),
) -> dict[str, Any]:
    """What a ``--due`` run did. ``listed`` is every portal due, before ``--limit`` or ``--sample``.

    ``waiting`` are the portals left out because their host refused us lately; ``platforms_waiting``, the platforms left out
    whole for that. Without them a platform that answers nothing would look like one with nothing due.
    The ``new`` counts are rows and links the warehouse did not hold before; ``None`` for a dry run.
    """
    status = Counter(r.status for r in night.results)
    asked = len(night.results) + night.crashed
    read = status["ok"] + status["empty"]
    refused = status["blocked"] + status["robots_disallowed"]
    today = date.today()
    due = Counter(t.platform for t in listed)
    answered = Counter(r.platform for r in night.results)
    return {
        "portals_due": len(listed),
        "due_by_group": {g: sum(1 for t in listed if t.due_group == g) for g in DUE_GROUPS},
        "portals_asked": asked,
        "portals_read": read,
        "refused": refused,
        "errors": asked - read - refused,
        "portals_not_written": night.not_written,
        "portals_left": len(listed) - asked,
        "platforms_stopped": night.platforms_stopped,
        "portals_waiting": len(waiting),
        "platforms_waiting": sorted(platforms_waiting),
        "network_down": night.network_down,
        "out_of_time": night.out_of_time,
        "meetings_new": night.new_meetings if applied else None,
        "agenda_links_new": night.new_agenda_links if applied else None,
        "minutes_links_new": night.new_minutes_links if applied else None,
        "upcoming_meetings_read": sum(
            1 for r in night.results for m in r.meetings if m.meeting_date and m.meeting_date >= today
        ),
        "seconds": round(seconds, 1),
        "by_platform": {
            p: {"due": due[p], "asked": answered[p], "seconds_reading": round(night.seconds_reading[p], 1)}
            for p in sorted(due)
        },
    }


def due_line(due: dict[str, Any]) -> str:
    """The one line a ``--due`` run ends with."""
    new = (
        "dry run, nothing written"
        if due["meetings_new"] is None
        else f"{due['meetings_new']:,} new meetings, {due['agenda_links_new']:,} new agenda links, "
        f"{due['minutes_links_new']:,} new minutes links"
    )
    return (
        f"Due portals: {due['portals_asked']:,} of {due['portals_due']:,} asked ({due['portals_read']:,} read, "
        f"{due['refused']:,} refused, {due['errors']:,} errors), {due['portals_left']:,} left; {new}; "
        f"{due['upcoming_meetings_read']:,} upcoming meetings read; {due['seconds'] / 60:.1f} minutes"
    )
