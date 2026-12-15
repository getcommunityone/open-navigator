"""GET /api/batch-jobs/launch stays fast when the totals query is slow (#3695)."""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

import api.routes.batch_jobs as bj


@pytest.fixture
def quiet_launch(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(bj, "_read_launches", list)
    monkeypatch.setattr(bj, "_write_launches", lambda _m: None)
    monkeypatch.setattr(bj, "_auto_resume_enabled", lambda: False)
    monkeypatch.setattr(bj, "_launch_step_statuses", list)
    monkeypatch.setattr(
        bj,
        "_launch_operator_signals",
        lambda _f, _r, _s: {
            "warning": "",
            "vpn_down": False,
            "billing_exhausted": False,
            "inactive_seconds": None,
        },
    )


def _slow_runtime(calls: list[int], seconds: float, value: tuple[int, str]):
    lock = threading.Lock()

    def _run() -> tuple[int, str]:
        with lock:
            calls.append(1)
        time.sleep(seconds)
        return value

    return _run


def test_overlapping_polls_share_one_totals_query(
    quiet_launch, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(bj, "_dashboard_runtime", _slow_runtime(calls, 0.3, (2, "")))
    monkeypatch.setattr(bj, "_any_launch_pid_alive", lambda: True)

    async def _many():
        return await asyncio.gather(*(bj.launch_status() for _ in range(5)))

    results = asyncio.run(_many())
    assert len(calls) == 1
    assert all(r.running == 2 and r.busy for r in results)


def test_no_live_launch_answers_from_last_totals_without_waiting(
    quiet_launch, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(bj, "_any_launch_pid_alive", lambda: False)

    async def _exercise():
        # First call: nothing cached yet, so it waits once (never guesses busy).
        monkeypatch.setattr(
            bj, "_dashboard_runtime", _slow_runtime(calls, 0.01, (3, ""))
        )
        first = await bj.launch_status()
        # Make the cache stale and the query slow; the poll must not wait for it.
        bj._runtime_cache["at"] = 0.0
        monkeypatch.setattr(
            bj, "_dashboard_runtime", _slow_runtime(calls, 2.0, (0, ""))
        )
        t0 = time.monotonic()
        second = await bj.launch_status()
        elapsed = time.monotonic() - t0
        task = bj._runtime_task
        assert task is not None
        await task  # the background refresh lands
        third = await bj.launch_status()
        return first, second, elapsed, third

    first, second, elapsed, third = asyncio.run(_exercise())
    assert first.running == 3 and first.busy is True
    assert elapsed < 1.0
    assert second.running == 3 and second.busy is True  # last known totals
    assert third.running == 0 and third.busy is False  # refreshed totals
    assert len(calls) == 2


def test_live_launch_waits_for_fresh_totals(
    quiet_launch, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(bj, "_any_launch_pid_alive", lambda: True)

    async def _exercise():
        monkeypatch.setattr(
            bj, "_dashboard_runtime", _slow_runtime(calls, 0.01, (1, ""))
        )
        await bj.launch_status()
        bj._runtime_cache["at"] = 0.0
        monkeypatch.setattr(
            bj, "_dashboard_runtime", _slow_runtime(calls, 0.05, (4, ""))
        )
        return await bj.launch_status()

    res = asyncio.run(_exercise())
    assert res.running == 4 and res.busy is True
    assert len(calls) == 2


def test_fresh_totals_are_reused_within_ttl(
    quiet_launch, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    monkeypatch.setattr(bj, "_any_launch_pid_alive", lambda: True)
    monkeypatch.setattr(bj, "_dashboard_runtime", _slow_runtime(calls, 0.0, (0, "")))

    async def _exercise():
        await bj.launch_status()
        await bj.launch_status()

    asyncio.run(_exercise())
    assert len(calls) == 1
