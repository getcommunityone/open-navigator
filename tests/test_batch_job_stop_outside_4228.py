"""Stop reaches a job started outside the page, and a running Discover says when its searches ran out (#4228)."""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import api.routes.batch_jobs as bj

needs_proc = pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="needs /proc")


@pytest.fixture()
def log(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_launch_enabled", lambda: True)
    monkeypatch.setattr("api.batch_jobs.batch_job_db.cancel_running_batches", lambda **_k: 0)
    log_dir = tmp_path / "data" / "cache" / "batch_jobs"
    log_dir.mkdir(parents=True)
    path = log_dir / "launch_discover_20261216_090350.log"
    path.write_text("2026-12-16 20:12:19.303 | INFO | m:f:1 - Discovering\n", encoding="utf-8")
    return path


def _writer(path: Path, *, ignore_term: bool = False) -> subprocess.Popen:
    code = (
        "import signal,sys,time\n"
        + ("signal.signal(signal.SIGTERM, signal.SIG_IGN)\n" if ignore_term else "")
        + "f=open(sys.argv[1],'a'); print('up', flush=True); time.sleep(60)"
    )
    # Same process group as this test run: stopping must not signal the group.
    proc = subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE)
    assert proc.stdout is not None
    proc.stdout.readline()
    return proc


def _stop(**kw) -> bj.StopResponse:
    return asyncio.run(bj.stop_pipeline(bj.StopRequest(**kw)))


@needs_proc
def test_stop_ends_an_outside_job_and_records_it(log: Path) -> None:
    proc = _writer(log)
    try:
        with open(log, "a", encoding="utf-8"):  # this process (the API) writes the log too and must survive
            res = _stop(step="discover")
        assert proc.wait(timeout=5) == -signal.SIGTERM
        assert (res.stopped, res.steps, res.pids) == (1, ["discover"], [proc.pid])
        assert log.with_suffix(".exit").read_text(encoding="utf-8").startswith("143\n")
        row = next(r for r in bj._launch_step_statuses() if r.step == "discover")
        assert (row.state, row.ended_reason) == ("exited", "stopped from this page")
    finally:
        proc.kill()
        proc.wait()


@needs_proc
def test_a_job_still_finishing_is_not_reported_as_stopped(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_OUTSIDE_STOP_WAIT_SECONDS", 0.5)
    proc = _writer(log, ignore_term=True)
    try:
        res = _stop(step="discover")
        assert res.stopped == 0 and "still finishing" in res.detail
        assert not log.with_suffix(".exit").exists()
        assert proc.poll() is None
    finally:
        proc.kill()
        proc.wait()


def test_a_child_started_while_stopping_is_stopped_too(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen = iter([{101, 102}, {103}, set()])
    killed: list[int] = []
    monkeypatch.setattr(bj, "_outside_logs", lambda: {"catalog": log})
    monkeypatch.setattr(bj, "_log_writer_pids", lambda paths: {paths[0]: next(seen)})
    monkeypatch.setattr(bj.os, "kill", lambda pid, _sig: killed.append(pid))
    assert bj._stop_outside_step("catalog", signal.SIGTERM) == ([101, 102, 103], True)
    assert killed == [101, 102, 103]


@needs_proc
@pytest.mark.parametrize("kw", [{}, {"step": "catalog"}])
def test_stop_all_or_another_step_leaves_an_outside_job_alone(log: Path, kw: dict) -> None:
    proc = _writer(log)
    try:
        res = _stop(**kw)
        assert res.pids == []
        assert proc.poll() is None
    finally:
        proc.kill()
        proc.wait()


def test_the_api_never_signals_itself(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_log_writer_pids", lambda paths: {p: {os.getpid(), os.getppid()} for p in paths})
    monkeypatch.setattr(bj.os, "kill", lambda *_a: pytest.fail("signalled itself"))
    assert bj._stop_outside_step("discover", signal.SIGTERM) == ([], True)


def _stopped(until: datetime | None) -> str:
    when = until.isoformat(timespec="minutes") if until else "a key is back"
    return f"... - YouTube API search stopped until {when}: every key is out of searches or quota (x)"


SKIPPED = "... - Not marking Shively as channel-checked: its YouTube API search was skipped (quota)"
RESUMED = "... - YouTube API search resumes: a key can search again"


@pytest.mark.parametrize(
    ("lines", "shown"),
    [
        ([], False),
        (["Discovering"], False),
        ([_stopped(datetime.now(UTC) + timedelta(hours=3)), "Discovering"], True),
        ([_stopped(datetime.now(UTC) - timedelta(hours=3)), "Discovering"], False),
        ([_stopped(None)], True),
        ([SKIPPED, "Discovering"], True),
        ([SKIPPED, RESUMED, "Discovering"], False),
        ([RESUMED, SKIPPED], True),
    ],
)
def test_the_searches_used_up_note(lines: list[str], shown: bool) -> None:
    assert bool(bj._discover_search_note(lines)) is shown
    if shown:
        assert "midnight Pacific" in bj._discover_search_note(lines)


@needs_proc
def test_the_note_is_on_a_running_discover_only(log: Path) -> None:
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(SKIPPED + "\n")
    proc = _writer(log)
    try:
        row = next(r for r in bj._launch_step_statuses() if r.step == "discover")
        assert row.state == "running" and row.note
    finally:
        proc.kill()
        proc.wait()
    assert next(r for r in bj._launch_step_statuses() if r.step == "discover").note == ""
