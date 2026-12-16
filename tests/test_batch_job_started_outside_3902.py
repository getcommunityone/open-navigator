"""A job started outside the page shows as running, not stopped (#3902)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

import api.routes.batch_jobs as bj

needs_proc = pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="needs /proc")


@pytest.fixture()
def log(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    log_dir = tmp_path / "data" / "cache" / "batch_jobs"
    log_dir.mkdir(parents=True)
    path = log_dir / "launch_discover_20261215_172108.log"
    path.write_text("2026-12-15 20:12:19.303 | SUCCESS  | __main__:main:233 - Done\n", encoding="utf-8")
    return path


def _hold(path: Path, mode: str) -> subprocess.Popen:
    code = f"import sys,time; f=open(sys.argv[1], {mode!r}); print('up', flush=True); time.sleep(60)"
    proc = subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE)
    assert proc.stdout is not None
    proc.stdout.readline()
    return proc


def _discover() -> bj.LaunchStepStatus:
    return next(r for r in bj._launch_step_statuses() if r.step == "discover")


@needs_proc
def test_a_log_a_live_process_writes_is_running_until_it_ends(log: Path) -> None:
    proc = _hold(log, "a")
    try:
        assert bj._steps_running_outside() == {"discover"}
        assert (_discover().state, _discover().ended_reason) == ("running", "started outside this page")
    finally:
        proc.kill()
        proc.wait()
    assert bj._steps_running_outside() == set()
    assert _discover().state == "vanished"


@needs_proc
def test_reading_the_log_does_not_count_as_running(log: Path) -> None:
    proc = _hold(log, "r")
    try:
        assert _discover().state == "vanished"
    finally:
        proc.kill()
        proc.wait()


def test_a_finished_log_is_not_checked(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log.with_suffix(".exit").write_text("0\n", encoding="utf-8")
    monkeypatch.setattr(bj, "_logs_with_live_writer", lambda paths: set(paths))
    assert bj._steps_running_outside() == set()
