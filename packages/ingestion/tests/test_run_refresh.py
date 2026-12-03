"""#1623: the runner runs download then load, stops on the first failure, and records status."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from ingestion.sources.run_refresh import run


def fake_runner(codes):
    calls = []

    def _run(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=codes[len(calls) - 1])

    return _run, calls


def test_runs_each_command_and_records_ok(tmp_path: Path):
    r, calls = fake_runner([0, 0])
    st = run([["py", "-m", "a"], ["py", "-m", "b"]], job_id="j1", key="lv", status_dir=tmp_path, dry_run=False, runner=r)
    assert calls == [["py", "-m", "a"], ["py", "-m", "b"]]
    assert st["state"] == "ok"
    assert json.loads((tmp_path / "j1.json").read_text())["state"] == "ok"


def test_stops_before_load_when_download_fails(tmp_path: Path):
    r, calls = fake_runner([3, 0])
    st = run([["py", "-m", "a"], ["py", "-m", "b"]], job_id="j2", key="lv", status_dir=tmp_path, dry_run=False, runner=r)
    assert calls == [["py", "-m", "a"]]
    assert st["state"] == "failed" and st["step"] == 0 and st["exit_code"] == 3


def test_dry_run_runs_nothing(tmp_path: Path):
    r, calls = fake_runner([0])
    st = run([["py", "-m", "a"]], job_id="j3", key="lv", status_dir=tmp_path, dry_run=True, runner=r)
    assert calls == [] and st["state"] == "dry_run" and st["commands"] == [["py", "-m", "a"]]


def test_runner_exception_records_failed_and_reraises(tmp_path: Path):
    import pytest

    def boom(cmd, **kw):
        raise OSError("no such interpreter")

    with pytest.raises(OSError):
        run([["py", "-m", "a"]], job_id="j4", key="lv", status_dir=tmp_path, dry_run=False, runner=boom)
    st = json.loads((tmp_path / "j4.json").read_text())
    assert st["state"] == "failed" and "no such interpreter" in st["error"] and st["finished_at"]
