"""Backup Drive setup must not leave dumps on the local disk (#4377)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def test_ln_sfn_into_existing_directory_nests_the_link(tmp_path: Path) -> None:
    """Evidence from #4377: ln -sfn into a real directory creates a nested link."""
    local = tmp_path / "open-navigator-backups"
    drive = tmp_path / "My Drive" / "open-navigator-backups"
    local.mkdir()
    (local / "README.md").write_text("tracked\n", encoding="utf-8")
    drive.mkdir(parents=True)
    subprocess.run(["ln", "-sfn", str(drive), str(local)], check=True)
    nested = local / "open-navigator-backups"
    assert nested.is_symlink(), "ln -sfn into a directory must nest (the #4377 failure mode)"
    assert local.is_dir() and not local.is_symlink()
    assert (local / "README.md").is_file()


def test_backup_preflight_rejects_a_plain_local_directory(tmp_path: Path) -> None:
    """make backup-preflight must fail when BACKUP_DIR is only a local folder."""
    local = tmp_path / "open-navigator-backups"
    local.mkdir()
    (local / "README.md").write_text("tracked\n", encoding="utf-8")
    env = {**os.environ, "BACKUP_DIR": str(local)}
    r = subprocess.run(
        ["make", "--no-print-directory", "backup-preflight"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0
    out = r.stdout + r.stderr
    assert "not the Google Drive backup folder" in out or "setup-backup-drive" in out


def test_backup_preflight_accepts_a_path_under_my_drive(tmp_path: Path) -> None:
    drive = tmp_path / "mnt" / "i" / "My Drive" / "open-navigator-backups"
    drive.mkdir(parents=True)
    env = {**os.environ, "BACKUP_DIR": str(drive)}
    r = subprocess.run(
        ["make", "--no-print-directory", "backup-preflight"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
