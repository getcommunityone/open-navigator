"""The launch log says whether its run is live, and how an ended run ended (#3967)."""

from __future__ import annotations

import asyncio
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
    path = log_dir / "launch_catalog_20261215_080355.log"
    path.write_text("[launch] 2026-12-15 08:03:55 step=catalog\nbash: uv: command not found\n", encoding="utf-8")
    return path


def _read(step: str = "catalog") -> bj.LaunchLogResponse:
    return asyncio.run(bj.launch_log(step=step, lines=50))


def test_ended_failed_run_says_not_live_with_exit_code(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    log.with_suffix(".exit").write_text("127\n", encoding="utf-8")
    out = _read()
    assert out.is_live is False
    assert out.exit_code == 127
    assert out.ended_reason == "exit 127"
    assert out.started_at is not None and out.started_at.startswith("2026-12-15T08:03:55")
    assert out.lines  # the old log is still shown, under the "Not running" line


def test_ended_good_run_says_finished(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    log.with_suffix(".exit").write_text("0\n", encoding="utf-8")
    out = _read()
    assert (out.is_live, out.exit_code, out.ended_reason) == (False, 0, "finished")


def test_dead_run_without_exit_file_is_vanished_not_live(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    monkeypatch.setattr(bj, "_logs_with_live_writer", lambda _paths: set())
    out = _read()
    assert out.is_live is False
    assert out.exit_code is None
    assert out.ended_reason == bj._VANISHED_REASON


def test_live_page_launch_is_live(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: True)
    bj._write_launches([{"pid": 4242, "step": "catalog", "log": str(log), "exit_path": str(log.with_suffix(".exit"))}])
    out = _read()
    assert (out.is_live, out.exit_code, out.ended_reason) == (True, None, "")


def test_live_launch_of_another_log_does_not_make_the_old_one_live(
    log: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: True)
    other = log.with_name("launch_discover_20261215_204700.log")
    other.write_text("", encoding="utf-8")
    bj._write_launches([{"pid": 4242, "step": "discover", "log": str(other)}])
    log.with_suffix(".exit").write_text("127\n", encoding="utf-8")
    assert _read().is_live is False


@needs_proc
def test_job_started_elsewhere_writing_the_log_is_live(log: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bj, "_pid_alive", lambda _pid: False)
    code = "import sys,time; f=open(sys.argv[1], 'a'); print('up', flush=True); time.sleep(60)"
    proc = subprocess.Popen([sys.executable, "-c", code, str(log)], stdout=subprocess.PIPE)
    try:
        assert proc.stdout is not None
        proc.stdout.readline()
        assert _read().is_live is True
    finally:
        proc.kill()
        proc.wait()


def test_started_at_is_none_for_an_unstamped_name(tmp_path: Path) -> None:
    assert bj._log_started_at(tmp_path / "launch_catalog_latest.log") is None
