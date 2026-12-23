"""hosting.dbt_guard: one dbt build at a time, and the lock goes with the dbt process (#3751)."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from hosting import dbt_guard

SRC = Path(dbt_guard.__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture()
def fake(tmp_path, monkeypatch):
    """A stand-in dbt that records how it was called, and sleeps when told to."""
    binary = tmp_path / "dbt"
    binary.write_text('#!/bin/sh\necho "$DBT_BUILD_GUARD|$*" >> "$FAKE_LOG"\nexec sleep "${FAKE_SLEEP:-0}"\n')
    binary.chmod(0o755)
    env = dict(os.environ, DBT_BIN=str(binary), DBT_BUILD_LOCK=str(tmp_path / "x" / "build.lock"),
               FAKE_LOG=str(tmp_path / "log"), PYTHONPATH=str(SRC))
    env.pop(dbt_guard.GUARD_ENV, None)
    return env


def _cmd(*args: str, wait: str = "0") -> list[str]:
    return [sys.executable, "-m", "hosting.dbt_guard", "--wait-minutes", wait, "--", *args]


def _start_holder(env: dict) -> subprocess.Popen:
    holder = subprocess.Popen(_cmd("build", "--select", "slow_one"), env=dict(env, FAKE_SLEEP="60"))
    log = Path(env["FAKE_LOG"])
    for _ in range(300):
        if log.exists() and "slow_one" in log.read_text():
            return holder
        time.sleep(0.1)
    holder.kill()
    raise AssertionError("the first build never started")


def test_a_second_build_is_refused_and_told_who_holds_the_lock(fake):
    holder = _start_holder(fake)
    try:
        second = subprocess.run(_cmd("run", "--select", "other"), env=fake, capture_output=True, text=True, timeout=60)
        assert second.returncode == dbt_guard.EXIT_BUSY
        assert f"pid {holder.pid}" in second.stderr and "slow_one" in second.stderr
        # a read-only command doesn't wait, and isn't marked as holding the lock
        assert subprocess.run(_cmd("ls"), env=fake, timeout=60).returncode == 0
        assert Path(fake["FAKE_LOG"]).read_text().splitlines() == ["held|build --select slow_one", "|ls"]
    finally:
        holder.kill()
        holder.wait()


def test_the_lock_goes_when_dbt_is_killed(fake):
    holder = _start_holder(fake)
    holder.send_signal(signal.SIGKILL)
    holder.wait()
    assert subprocess.run(_cmd("build", "--select", "next"), env=fake, timeout=60).returncode == 0


def test_a_waiting_build_starts_when_the_first_ends(fake):
    holder = _start_holder(fake)
    second = subprocess.Popen(_cmd("build", "--select", "next", wait="2"), env=fake)
    time.sleep(2)
    assert second.poll() is None and "next" not in Path(fake["FAKE_LOG"]).read_text()
    holder.kill()
    holder.wait()
    assert second.wait(timeout=60) == 0


def test_dbt_exit_code_is_passed_through(fake, tmp_path):
    failing = tmp_path / "bad"
    failing.write_text("#!/bin/sh\nexit 2\n")
    failing.chmod(0o755)
    assert subprocess.run(_cmd("build"), env=dict(fake, DBT_BIN=str(failing)), timeout=60).returncode == 2


def test_the_dbt_project_checks_the_lock_first():
    text = (ROOT / "dbt_project" / "dbt_project.yml").read_text()
    hooks = [ln.strip() for ln in text.split("on-run-start:")[1].splitlines() if ln.strip().startswith("- ")]
    assert hooks[0] == '- "{{ require_build_guard() }}"'
    assert dbt_guard.GUARD_ENV in (ROOT / "dbt_project" / "macros" / "require_build_guard.sql").read_text()


@pytest.mark.parametrize(("callers", "sent"), [(None, "false"), ("true", "true")])
def test_dbt_sends_no_usage_statistics_unless_asked(fake, tmp_path, callers, sent):
    """#5106: with the network frozen, dbt hung for hours while posting them."""
    shows = tmp_path / "shows"
    shows.write_text('#!/bin/sh\necho "stats=$DBT_SEND_ANONYMOUS_USAGE_STATS"\n')
    shows.chmod(0o755)
    env = {k: v for k, v in fake.items() if k != "DBT_SEND_ANONYMOUS_USAGE_STATS"} | {"DBT_BIN": str(shows)}
    if callers:
        env["DBT_SEND_ANONYMOUS_USAGE_STATS"] = callers
    out = subprocess.run(_cmd("parse"), env=env, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == f"stats={sent}"
