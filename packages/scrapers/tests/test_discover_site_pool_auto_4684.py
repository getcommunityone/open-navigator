"""The website-read pool sized from free resources (#4684)."""

from __future__ import annotations

import asyncio

import pytest
from scrapers.youtube.discover_speed import (
    DEFAULT_SITE_POOL,
    MAX_AUTO_SITE_POOL,
    MIN_AUTO_SITE_POOL,
    DiscoverTimer,
    SitePoolSizer,
    SiteReadPool,
    auto_site_pool_size,
    parse_site_pool,
)


def test_an_idle_machine_reads_the_most_sites_at_once():
    size, reason = auto_site_pool_size(cores=8, load1=0.0, available_gb=20.0)
    assert size == MAX_AUTO_SITE_POOL
    assert reason == "load 0.0 on 8 cores, 20.0 GB free"


def test_a_half_busy_machine_reads_about_half():
    size, _ = auto_site_pool_size(cores=8, load1=6.0, available_gb=20.0)
    assert size == 16


def test_an_overloaded_machine_gets_the_floor():
    # 2026-12-18 23:32: load 22.7 on 8 cores
    size, _ = auto_site_pool_size(cores=8, load1=22.7, available_gb=14.8)
    assert size == MIN_AUTO_SITE_POOL


def test_low_memory_caps_the_pool():
    size, reason = auto_site_pool_size(cores=8, load1=0.5, available_gb=6.0)
    assert size == 12
    assert "6.0 GB free" in reason


def test_never_fewer_than_the_fixed_default():
    assert MIN_AUTO_SITE_POOL == DEFAULT_SITE_POOL == 8
    size, _ = auto_site_pool_size(cores=8, load1=0.5, available_gb=1.0)
    assert size == DEFAULT_SITE_POOL


def test_unknown_memory_does_not_cap_the_pool():
    size, reason = auto_site_pool_size(cores=8, load1=0.0, available_gb=0.0)
    assert size == MAX_AUTO_SITE_POOL
    assert "free memory unknown" in reason


@pytest.mark.parametrize(
    ("raw", "expected"), [("auto", None), ("AUTO", None), ("0", 0), ("12", 12), (5, 5)]
)
def test_site_pool_option(raw, expected):
    assert parse_site_pool(raw) == expected


def test_a_negative_site_pool_is_refused():
    with pytest.raises(ValueError):
        parse_site_pool("-1")


def test_a_fixed_size_never_changes():
    sizer = SitePoolSizer(12, every=1, probe=lambda: (8, 0.0, 20.0))
    pool = SiteReadPool(lambda url: asyncio.sleep(0), size=sizer.size)
    assert sizer.size == 12
    assert sizer.note == "pool 12: fixed by --site-pool"
    for _ in range(5):
        assert sizer.place_done(pool) is None
    assert pool.size == 12


def test_auto_resizes_every_n_places_as_load_changes():
    loads = iter([0.0, 0.0, 22.0])
    logged: list[str] = []
    sizer = SitePoolSizer(
        None,
        every=2,
        probe=lambda: (8, next(loads), 20.0),
        log=lambda *a: logged.append(a[0]),
    )
    pool = SiteReadPool(lambda url: asyncio.sleep(0), size=sizer.size)
    assert sizer.size == MAX_AUTO_SITE_POOL
    assert sizer.place_done(pool) is None  # place 1: not due
    assert sizer.place_done(pool) is None  # place 2: load still 0, same size
    sizer.place_done(pool)
    assert sizer.place_done(pool) == MIN_AUTO_SITE_POOL  # place 4: load 22
    assert pool.size == MIN_AUTO_SITE_POOL
    assert sizer.note.startswith(f"pool {MIN_AUTO_SITE_POOL}: load 22.0 on 8 cores")
    assert logged


def test_an_unreadable_machine_keeps_the_default():
    def broken() -> tuple[int, float, float]:
        raise OSError("no /proc")

    sizer = SitePoolSizer(None, probe=broken)
    assert sizer.size == DEFAULT_SITE_POOL
    assert "resources unreadable" in sizer.note


def test_the_timing_line_names_the_pool_size():
    lines: list[str] = []
    timer = DiscoverTimer(every=1, log=lines.append)
    timer.pool_note = "pool 12: load 3.1 on 8 cores, 14.8 GB free"
    timer.place_done()
    assert lines and lines[0].endswith("; pool 12: load 3.1 on 8 cores, 14.8 GB free")


def _counting_pool(size: int, hold: asyncio.Event):
    state = {"now": 0, "peak": 0}

    async def read(url: str) -> str:
        state["now"] += 1
        state["peak"] = max(state["peak"], state["now"])
        await hold.wait()
        state["now"] -= 1
        return url

    return SiteReadPool(read, size=size), state


def test_a_bigger_pool_lets_waiting_reads_start():
    async def run() -> dict[str, int]:
        hold = asyncio.Event()
        pool, state = _counting_pool(2, hold)
        for i in range(6):
            pool.prefetch(str(i), f"https://site{i}.gov")
        await asyncio.sleep(0.01)
        assert state["now"] == 2
        pool.resize(5)
        await asyncio.sleep(0.01)
        assert state["now"] == 5
        hold.set()
        await asyncio.gather(
            *(pool.get(str(i), f"https://site{i}.gov") for i in range(6))
        )
        return state

    state = asyncio.run(run())
    assert state["peak"] == 5


def test_a_smaller_pool_lets_running_reads_finish_and_starts_no_more():
    async def run() -> dict[str, int]:
        hold = asyncio.Event()
        pool, state = _counting_pool(4, hold)
        for i in range(8):
            pool.prefetch(str(i), f"https://site{i}.gov")
        await asyncio.sleep(0.01)
        assert state["now"] == 4
        pool.resize(1)
        hold.set()
        results = await asyncio.gather(
            *(pool.get(str(i), f"https://site{i}.gov") for i in range(8))
        )
        assert results == [f"https://site{i}.gov" for i in range(8)]
        return state

    state = asyncio.run(run())
    assert state["peak"] == 4


def test_one_read_at_a_time_per_host_still_holds_after_a_resize():
    async def run() -> int:
        busy = {"now": 0, "peak": 0}

        async def read(url: str) -> str:
            busy["now"] += 1
            busy["peak"] = max(busy["peak"], busy["now"])
            await asyncio.sleep(0.01)
            busy["now"] -= 1
            return url

        pool = SiteReadPool(read, size=1)
        pool.resize(8)
        await asyncio.gather(
            *(pool.get(str(i), f"https://same.gov/page{i}") for i in range(5))
        )
        return busy["peak"]

    assert asyncio.run(run()) == 1
