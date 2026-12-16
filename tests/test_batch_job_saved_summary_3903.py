"""The first Batch jobs load after an API restart answers from the saved summary (#3903)."""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

import api.routes.batch_jobs as bj

KW: dict[str, Any] = {
    "refresh_files": False,
    "enrich_bronze": False,
    "detail": "summary",
    "batch_limit": 25,
    "cohort": "all",
}


def _payload(done: int, *, at: datetime | None = None, rows: bool = True) -> dict[str, Any]:
    row = {"scope": "ALL", "stage": "videos", "done": done, "total": done, "failed": 0, "last_at": ""}
    return {
        "generated_at": (at or datetime.now(UTC)).isoformat(),
        "last_activity_at": "",
        "totals": {},
        "batches": [],
        "stage_report": {"states": [], "rows": [row] if rows else []},
        "source": "database",
        "detail": "summary",
    }


def _done(payload: dict[str, Any]) -> int:
    return payload["stage_report"]["rows"][0]["done"]


@pytest.fixture()
def saved(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setenv("BATCH_JOBS_SAVE_SUMMARY", "1")
    monkeypatch.delenv("BATCH_JOBS_DASHBOARD_TTL_SECONDS", raising=False)
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    for name in ("_DASH_CACHE", "_DASH_INFLIGHT", "_saved_at"):
        monkeypatch.setattr(bj, name, {})
    monkeypatch.setattr(bj, "_DASH_FAILED", set())
    return tmp_path / "data" / "cache" / "batch_jobs" / "dashboard_summary_all.json"


def _counts(monkeypatch: pytest.MonkeyPatch, done: int, seconds: float = 0.3, *, rows: bool = True) -> list[int]:
    calls: list[int] = []

    async def load(**_kw: Any) -> dict[str, Any]:
        calls.append(1)
        await asyncio.sleep(seconds)
        return _payload(done, rows=rows)

    monkeypatch.setattr(bj, "_load_dashboard_async", load)
    return calls


def test_after_a_restart_the_saved_numbers_come_first_then_the_new_ones(monkeypatch, saved: Path) -> None:
    bj._save_summary(KW, _payload(5))
    _counts(monkeypatch, 9)

    async def run() -> tuple[dict[str, Any], float, dict[str, Any]]:
        start = time.monotonic()
        first = await bj._load_dashboard_cached(**KW)
        took = time.monotonic() - start
        await asyncio.sleep(0.5)
        return first, took, await bj._load_dashboard_cached(**KW)

    first, took, second = asyncio.run(run())
    assert (_done(first), first["from_saved"]) == (5, True)
    assert took < 0.25
    assert _done(second) == 9
    assert not second.get("from_saved")


def test_with_nothing_saved_the_first_call_waits_for_the_real_counts(monkeypatch, saved: Path) -> None:
    _counts(monkeypatch, 9)
    first = asyncio.run(bj._load_dashboard_cached(**KW))
    assert _done(first) == 9
    assert not first.get("from_saved")
    assert _done(json.loads(saved.read_text())["payload"]) == 9


@pytest.mark.parametrize(
    "text",
    [
        "{not json",
        "[]",
        json.dumps({"version": 0, "payload": _payload(5)}),
        json.dumps({"version": 1, "payload": {"generated_at": "2026-12-15T00:00:00+00:00"}}),
        json.dumps({"version": 1, "payload": _payload(5, at=datetime.now(UTC) - timedelta(days=8))}),
    ],
)
def test_a_damaged_old_format_or_week_old_copy_is_ignored(saved: Path, text: str) -> None:
    saved.parent.mkdir(parents=True)
    saved.write_text(text, encoding="utf-8")
    assert bj._read_saved_summary(KW) is None


def test_an_empty_count_does_not_replace_a_good_copy(saved: Path) -> None:
    bj._save_summary(KW, _payload(5))
    bj._saved_at.clear()
    bj._save_summary(KW, _payload(0, rows=False))
    assert _done(json.loads(saved.read_text())["payload"]) == 5


def test_after_a_failed_count_the_saved_numbers_say_so_until_one_works(monkeypatch, saved: Path) -> None:
    bj._save_summary(KW, _payload(5))

    async def broken(**_kw: Any) -> dict[str, Any]:
        await asyncio.sleep(0.2)
        raise OSError("database is down")

    async def run() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        monkeypatch.setattr(bj, "_load_dashboard_async", broken)
        first = await bj._load_dashboard_cached(**KW)
        await asyncio.sleep(0.4)
        _counts(monkeypatch, 9, 0.2)
        second = await bj._load_dashboard_cached(**KW)
        await asyncio.sleep(0.4)
        return first, second, await bj._load_dashboard_cached(**KW)

    first, second, third = asyncio.run(run())
    assert (first["from_saved"], first["update_failed"]) == (True, False)
    assert (second["from_saved"], second["update_failed"]) == (True, True)
    assert _done(third) == 9 and not third.get("from_saved")


def test_the_page_and_its_stream_share_one_count(monkeypatch, saved: Path) -> None:
    calls = _counts(monkeypatch, 9)

    async def run() -> list[dict[str, Any]]:
        return await asyncio.gather(bj._load_dashboard_cached(**KW), bj._start_dashboard_load(**KW))

    assert [_done(p) for p in asyncio.run(run())] == [9, 9]
    assert len(calls) == 1


def test_other_requests_are_never_saved(saved: Path) -> None:
    for change in ({"detail": "full"}, {"refresh_files": True}, {"batch_limit": 5}, {"cohort": "../x"}):
        assert bj._saved_summary_path({**KW, **change}) is None
