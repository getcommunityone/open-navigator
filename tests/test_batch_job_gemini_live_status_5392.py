"""#5392: live Gemini running status. The 24-hour speaker count is in test_batch_job_stage_report_cohort.py (#5706)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

import api.batch_jobs.batch_job_db as bdb
import api.routes.batch_jobs as bj

needs_proc = pytest.mark.skipif(not Path("/proc/self/fd").is_dir(), reason="needs /proc")


def _hold(path: Path) -> subprocess.Popen:
    code = "import sys,time; f=open(sys.argv[1], 'a'); print('up', flush=True); time.sleep(60)"
    proc = subprocess.Popen([sys.executable, "-c", code, str(path)], stdout=subprocess.PIPE)
    assert proc.stdout is not None
    proc.stdout.readline()
    return proc


@needs_proc
def test_launch_step_statuses_reports_live_gemini_free_daily(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(bj, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(bj, "_read_launches", list)
    log_dir = tmp_path / "data" / "cache" / "gemini_free_daily"
    log_dir.mkdir(parents=True)
    log_path = log_dir / "free_daily.log"
    log_path.write_text(
        "2026-12-25 21:26:10 | INFO | slice 19800-21600s: 233 turns AQ.secretToken123\n\n",
        encoding="utf-8",
    )

    # Without a live writer, gemini-free-daily is omitted.
    assert not any(r.step == "gemini-free-daily" for r in bj._launch_step_statuses())

    proc = _hold(log_path)
    try:
        rows = [r for r in bj._launch_step_statuses() if r.step == "gemini-free-daily"]
        assert len(rows) == 1
        row = rows[0]
        assert row.state == "running"
        assert row.ended_reason == bj._OUTSIDE_NOTE
        assert "233 turns" in row.last_line
        assert "AQ.secretToken123" not in row.last_line
        assert "<key>" in row.last_line
        assert row.last_at != ""
        assert "gemini-free-daily" not in bj._LAUNCH_STEPS
    finally:
        proc.kill()
        proc.wait()
