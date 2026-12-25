"""Tests for YouTube lock runtime budget and nightly yield window (#5317)."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest
from scrapers.youtube import continuous, lock_window

REPO_ROOT = Path(__file__).resolve().parents[3]
PRIORITY_SCRIPT = REPO_ROOT / "packages" / "scrapers" / "scripts" / "youtube_run_priority_states_last_n.sh"


def test_parse_hhmm_window() -> None:
    assert lock_window.parse_hhmm_window("02:00-05:30") == ((2, 0), (5, 30))
    assert lock_window.parse_hhmm_window("23:30-05:30") == ((23, 30), (5, 30))
    for disabled in ("", "off", "OFF", "none", "0", "false"):
        assert lock_window.parse_hhmm_window(disabled) is None
    for bad in ("02:00", "25:00-05:00", "02:60-05:00", "02:00-02:00", "aa:bb-cc:dd"):
        with pytest.raises(ValueError):
            lock_window.parse_hhmm_window(bad)


def test_should_yield_on_max_hours() -> None:
    started = 1_700_000_000.0
    dt_midday = datetime(2026, 12, 25, 12, 0)
    should, reason = lock_window.should_yield_youtube_lock(
        started, started + 3.9 * 3600, max_hours=4.0, yield_window=((2, 0), (5, 30)), local_now=dt_midday
    )
    assert should is False
    assert reason == ""

    should, reason = lock_window.should_yield_youtube_lock(
        started, started + 4.0 * 3600, max_hours=4.0, yield_window=((2, 0), (5, 30)), local_now=dt_midday
    )
    assert should is True
    assert "MAX_HOURS=4" in reason


def test_should_yield_on_window_including_overnight() -> None:
    started = 1_700_000_000.0
    window = lock_window.parse_hhmm_window("02:00-05:30")
    assert lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=4.0, yield_window=window, local_now=datetime(2026, 12, 25, 1, 59)
    )[0] is False
    should, reason = lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=4.0, yield_window=window, local_now=datetime(2026, 12, 25, 2, 0)
    )
    assert should is True
    assert "02:00-05:30" in reason
    assert lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=4.0, yield_window=window, local_now=datetime(2026, 12, 25, 5, 30)
    )[0] is False

    overnight = lock_window.parse_hhmm_window("23:30-05:30")
    assert lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=None, yield_window=overnight, local_now=datetime(2026, 12, 25, 23, 45)
    )[0] is True
    assert lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=None, yield_window=overnight, local_now=datetime(2026, 12, 25, 1, 15)
    )[0] is True
    assert lock_window.should_yield_youtube_lock(
        started, started + 60, max_hours=None, yield_window=overnight, local_now=datetime(2026, 12, 25, 12, 0)
    )[0] is False


def test_cli_exit_codes(capsys: pytest.CaptureFixture[str]) -> None:
    now = 1_700_000_000.0
    assert lock_window.main(["--started-epoch", str(now), "--now-epoch", str(now + 60), "--max-hours", "4"]) == 0
    assert lock_window.main(["--started-epoch", str(now), "--now-epoch", str(now + 5 * 3600), "--max-hours", "4"]) == 10
    assert "MAX_HOURS=4" in capsys.readouterr().out
    assert lock_window.main(["--started-epoch", str(now), "--max-hours", "bad"]) == 2
    assert lock_window.main(["--started-epoch", str(now), "--yield-window", "99:00-10:00"]) == 2


def test_priority_script_syntax_and_yield_releases_lock(tmp_path: Path) -> None:
    syntax = subprocess.run(["bash", "-n", str(PRIORITY_SCRIPT)], capture_output=True, text=True, check=False)
    assert syntax.returncode == 0, syntax.stderr

    # Minimal stub python that satisfies lock_window (real module) and exits cleanly for any other call.
    real_python = Path(os.environ.get("PYTHON", sys.executable))
    lock_file = tmp_path / "youtube.lock"
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_py = fake_bin / "fake-python"
    fake_py.write_text(
        f"""#!/usr/bin/env bash
if [[ "${{1:-}}" == "-m" && "${{2:-}}" == "scrapers.youtube.lock_window" ]]; then
  PYTHONPATH="{REPO_ROOT / 'packages' / 'scrapers' / 'src'}" exec "{real_python}" "$@"
fi
if [[ "${{1:-}}" == "-m" && "${{2:-}}" == "scrapers.youtube.vpn_guard" ]]; then
  exit 0
fi
echo "UNEXPECTED CALL: $*" >&2
exit 99
""",
        encoding="utf-8",
    )
    fake_py.chmod(0o755)

    # Set MAX_HOURS=0.0001 and a short sleep-free yield: force start epoch slightly in the past via fake date.
    fake_date = fake_bin / "date"
    past_epoch = int(time.time()) - 7200
    fake_date.write_text(
        f"""#!/usr/bin/env bash
if [[ "${{1:-}}" == "+%s" ]]; then
  echo "{past_epoch}"
  exit 0
fi
exec /usr/bin/date "$@"
""",
        encoding="utf-8",
    )
    fake_date.chmod(0o755)

    env = {
        **os.environ,
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
        "PYTHON": str(fake_py),
        "YOUTUBE_LOCK_PATH": str(lock_file),
        "MAX_HOURS": "1",
        "YIELD_WINDOW": "off",
        "DRY_RUN": "1",
        "BATCH_STATUS": "0",
    }
    proc = subprocess.run(
        ["bash", str(PRIORITY_SCRIPT), "catalog"],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout}\nstderr={proc.stderr}"
    assert "yielding youtube.lock" in proc.stdout

    # Confirm youtube.lock is immediately acquirable by scrapers.youtube.continuous after clean exit.
    with continuous.youtube_lock(lock_file, wait_seconds=0):
        pass
