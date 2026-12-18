"""Shared ``youtube.lock`` enforcement for ``youtube_run_priority_states_last_n.sh`` (#4444).

Runs the real shell launcher in an isolated temporary directory with a fake Python
interpreter. No network, no database, no YouTube traffic.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT_REL = Path("packages/scrapers/scripts/youtube_run_priority_states_last_n.sh")
SCRIPT = REPO / SCRIPT_REL


def _prepare_sandbox(tmp_path: Path) -> tuple[Path, Path]:
    script = tmp_path / SCRIPT_REL
    script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SCRIPT, script)
    fake_python = tmp_path / "fake-python"
    fake_python.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    fake_python.chmod(0o755)
    return script, fake_python


def _base_env(fake_python: Path, home: Path, **extra: str) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "PYTHON": str(fake_python),
        "DRY_RUN": "1",
        "STATES": "HI",
        "BATCH_STATUS": "0",
    }
    env.update(extra)
    return env


def test_launcher_shell_syntax() -> None:
    done = subprocess.run(
        ["bash", "-n", str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("step", ["catalog", "captions", "each", "all"])
def test_youtube_steps_exit_75_when_lock_held(tmp_path: Path, step: str) -> None:
    script, fake_python = _prepare_sandbox(tmp_path)
    lock_path = tmp_path / "locks" / "youtube.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    holder = {"pid": 4242, "since": "2026-12-18T00:00:00+00:00", "argv": "continuous"}
    holder_json = json.dumps(holder)

    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.ftruncate(fd, 0)
        os.pwrite(fd, holder_json.encode("utf-8"), 0)

        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script), step],
            env=_base_env(fake_python, tmp_path / "home", YOUTUBE_LOCK_PATH=str(lock_path)),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        assert done.returncode == 75, done.stdout + done.stderr
        assert "already held" in done.stderr
        assert str(lock_path) in done.stderr
        # Must never unlink the lock file or truncate the active holder's metadata.
        assert lock_path.exists()
        assert lock_path.read_text(encoding="utf-8") == holder_json
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def test_default_lock_path_matches_continuous_crawler(tmp_path: Path) -> None:
    script, fake_python = _prepare_sandbox(tmp_path)
    home = tmp_path / "home"
    default_lock = home / ".cache" / "open-navigator" / "youtube.lock"
    default_lock.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(default_lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script), "catalog"],
            env=_base_env(fake_python, home),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert done.returncode == 75, done.stdout + done.stderr
        assert str(default_lock) in done.stderr
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def test_free_lock_acquired_writes_metadata_and_is_not_unlinked(tmp_path: Path) -> None:
    script, fake_python = _prepare_sandbox(tmp_path)
    lock_path = tmp_path / "free" / "youtube.lock"

    done = subprocess.run(
        ["bash", "--noprofile", "--norc", str(script), "catalog"],
        env=_base_env(fake_python, tmp_path / "home", YOUTUBE_LOCK_PATH=str(lock_path)),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert lock_path.exists()
    meta = json.loads(lock_path.read_text(encoding="utf-8"))
    assert isinstance(meta["pid"], int)
    assert meta["argv"] == "youtube_run_priority_states_last_n.sh catalog"
    assert "since" in meta

    # Lock must be released cleanly after the script exits.
    fd = os.open(lock_path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


@pytest.mark.parametrize(("arg", "expected_rc"), [("--help", 0), ("-h", 0), ("bogus", 1)])
def test_usage_and_invalid_step_skip_lock(tmp_path: Path, arg: str, expected_rc: int) -> None:
    script, fake_python = _prepare_sandbox(tmp_path)
    lock_path = tmp_path / "never-created" / "youtube.lock"

    done = subprocess.run(
        ["bash", "--noprofile", "--norc", str(script), arg],
        env=_base_env(fake_python, tmp_path / "home", YOUTUBE_LOCK_PATH=str(lock_path)),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert done.returncode == expected_rc, done.stdout + done.stderr
    assert "Usage:" in done.stderr
    assert not lock_path.exists()


@pytest.mark.parametrize("step", ["analyze-light", "list"])
def test_non_youtube_steps_do_not_contend_on_youtube_lock(tmp_path: Path, step: str) -> None:
    script, fake_python = _prepare_sandbox(tmp_path)
    lock_path = tmp_path / "locks" / "youtube.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script), step],
            env=_base_env(fake_python, tmp_path / "home", YOUTUBE_LOCK_PATH=str(lock_path)),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert done.returncode == 0, done.stdout + done.stderr
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
