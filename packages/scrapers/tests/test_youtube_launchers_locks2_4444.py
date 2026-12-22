"""Shared ``youtube.lock`` enforcement for remaining YouTube shell launchers (#4444).

Covers:
- ``packages/scrapers/scripts/youtube_run_launch_cities_all.sh``
- ``packages/scrapers/scripts/youtube_run_launch_cities_resume.sh``
- ``packages/scrapers/scripts/youtube_run_backfill_bronze_youtube_publish_dates.sh``

Runs each real shell launcher in an isolated temporary directory with fake
``.venv``/``python``/``psql``/``dbt.sh`` stubs. No network, no database, no
YouTube traffic.
"""

from __future__ import annotations

import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = [
    "youtube_run_launch_cities_all.sh",
    "youtube_run_launch_cities_resume.sh",
    "youtube_run_backfill_bronze_youtube_publish_dates.sh",
]
SCRIPT_PATHS = [REPO / "packages/scrapers/scripts" / name for name in SCRIPTS]


def _prepare_sandbox(tmp_path: Path, script_name: str, *, probe_lock: bool = False) -> tuple[Path, Path]:
    script_rel = Path("packages/scrapers/scripts") / script_name
    script = tmp_path / script_rel
    script.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / script_rel, script)

    venv_bin = tmp_path / ".venv" / "bin"
    venv_bin.mkdir(parents=True, exist_ok=True)

    # Fake python stub (optionally asserts the lock file is actively held during execution).
    fake_python = venv_bin / "python"
    if probe_lock:
        fake_python.write_text(
            f"#!{sys.executable}\n"
            "import fcntl, os, sys\n"
            "lock_path = os.environ['PROBE_LOCK_PATH']\n"
            "fd = os.open(lock_path, os.O_RDWR)\n"
            "try:\n"
            "    try:\n"
            "        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
            "    except BlockingIOError:\n"
            "        raise SystemExit(0)\n"
            "    fcntl.flock(fd, fcntl.LOCK_UN)\n"
            "    sys.stderr.write('LOCK WAS NOT HELD DURING CHILD EXECUTION\\n')\n"
            "    raise SystemExit(99)\n"
            "finally:\n"
            "    os.close(fd)\n",
            encoding="utf-8",
        )
    else:
        fake_python.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    fake_python.chmod(0o755)

    # Minimal .venv/bin/activate that puts fake python/psql on PATH.
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir(parents=True, exist_ok=True)
    fake_psql = fake_bin / "psql"
    fake_psql.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    fake_psql.chmod(0o755)

    activate = venv_bin / "activate"
    activate.write_text(
        f'export PATH="{venv_bin}:{fake_bin}:$PATH"\n',
        encoding="utf-8",
    )

    # Stub ./scripts/dbt.sh for launch_cities scripts.
    dbt_sh = tmp_path / "scripts" / "dbt.sh"
    dbt_sh.parent.mkdir(parents=True, exist_ok=True)
    dbt_sh.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
    dbt_sh.chmod(0o755)

    # Stub backfill python target path for symmetry.
    backfill_py = tmp_path / "packages/scrapers/src/scrapers/youtube/backfill_bronze_youtube_publish_dates.py"
    backfill_py.parent.mkdir(parents=True, exist_ok=True)
    backfill_py.write_text("# stub\n", encoding="utf-8")

    return script, tmp_path / "home"


def _base_env(tmp_path: Path, home: Path, **extra: str) -> dict[str, str]:
    log_file = tmp_path / "run.log"
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "OPEN_NAVIGATOR_DATABASE_URL": "postgresql://stub/stub",
        "SKIP_DBT": "1",
        "LOG": str(log_file),
    }
    env.update(extra)
    return env


@pytest.mark.parametrize("script_path", SCRIPT_PATHS, ids=SCRIPTS)
def test_launcher_shell_syntax(script_path: Path) -> None:
    done = subprocess.run(
        ["bash", "-n", str(script_path)],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("script_name", SCRIPTS)
def test_launcher_exits_75_when_lock_held(tmp_path: Path, script_name: str) -> None:
    script, home = _prepare_sandbox(tmp_path, script_name)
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
            ["bash", "--noprofile", "--norc", str(script)],
            env=_base_env(tmp_path, home, YOUTUBE_LOCK_PATH=str(lock_path)),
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


@pytest.mark.parametrize("script_name", SCRIPTS)
def test_default_lock_path_matches_continuous_crawler(tmp_path: Path, script_name: str) -> None:
    script, home = _prepare_sandbox(tmp_path, script_name)
    default_lock = home / ".cache" / "open-navigator" / "youtube.lock"
    default_lock.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(default_lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script)],
            env=_base_env(tmp_path, home),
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


@pytest.mark.parametrize("script_name", SCRIPTS)
def test_free_lock_acquired_held_during_child_and_not_unlinked(tmp_path: Path, script_name: str) -> None:
    script, home = _prepare_sandbox(tmp_path, script_name, probe_lock=True)
    lock_path = tmp_path / "free" / "youtube.lock"

    done = subprocess.run(
        ["bash", "--noprofile", "--norc", str(script)],
        env=_base_env(
            tmp_path,
            home,
            YOUTUBE_LOCK_PATH=str(lock_path),
            PROBE_LOCK_PATH=str(lock_path),
        ),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert lock_path.exists()
    meta = json.loads(lock_path.read_text(encoding="utf-8"))
    assert isinstance(meta["pid"], int)
    assert meta["argv"] == script_name
    assert "since" in meta

    # Lock must be released cleanly after the script (or exec'd child) exits.
    fd = os.open(lock_path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


@pytest.mark.parametrize(
    "script_name",
    ["youtube_run_launch_cities_all.sh", "youtube_run_launch_cities_resume.sh"],
)
@pytest.mark.parametrize("arg", ["--help", "-h"])
def test_launch_cities_help_skips_lock(tmp_path: Path, script_name: str, arg: str) -> None:
    script, home = _prepare_sandbox(tmp_path, script_name)
    lock_path = tmp_path / "never-created" / "youtube.lock"

    done = subprocess.run(
        ["bash", "--noprofile", "--norc", str(script), arg],
        env=_base_env(tmp_path, home, YOUTUBE_LOCK_PATH=str(lock_path)),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert "Usage:" in done.stderr
    assert not lock_path.exists()


@pytest.mark.parametrize("args", [["--help"], ["-h"], ["--limit", "5", "-h"]])
def test_backfill_help_skips_lock_even_when_held(tmp_path: Path, args: list[str]) -> None:
    script, home = _prepare_sandbox(tmp_path, "youtube_run_backfill_bronze_youtube_publish_dates.sh")
    lock_path = tmp_path / "locks" / "youtube.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script), *args],
            env=_base_env(tmp_path, home, YOUTUBE_LOCK_PATH=str(lock_path)),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert done.returncode == 0, done.stdout + done.stderr
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


def test_backfill_preserves_caller_lock_path_across_dotenv(tmp_path: Path) -> None:
    script, home = _prepare_sandbox(
        tmp_path,
        "youtube_run_backfill_bronze_youtube_publish_dates.sh",
        probe_lock=True,
    )
    caller_lock = tmp_path / "caller" / "youtube.lock"
    dotenv_lock = tmp_path / "dotenv" / "youtube.lock"
    dotenv_lock.parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".env").write_text(f'YOUTUBE_LOCK_PATH="{dotenv_lock}"\n', encoding="utf-8")

    # Hold the .env lock to prove the launcher uses caller_lock, not dotenv_lock.
    fd = os.open(dotenv_lock, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", str(script), "--dry-run"],
            env=_base_env(
                tmp_path,
                home,
                YOUTUBE_LOCK_PATH=str(caller_lock),
                PROBE_LOCK_PATH=str(caller_lock),
            ),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert done.returncode == 0, done.stdout + done.stderr
        assert caller_lock.exists()
        assert json.loads(caller_lock.read_text(encoding="utf-8"))["argv"] == (
            "youtube_run_backfill_bronze_youtube_publish_dates.sh"
        )
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
