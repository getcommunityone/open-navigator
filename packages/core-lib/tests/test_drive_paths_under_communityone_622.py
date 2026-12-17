"""Every Google Drive path this repository names sits under ``My Drive/CommunityOne/`` (#622).

A path straight under ``My Drive`` makes a new folder at the top of the owner's Drive, beside personal ones.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]

# "My Drive/<folder>" (Drive for Desktop), "MyDrive/<folder>" (Colab), and a rclone remote "gdrive:<folder>".
DRIVE_PATH = re.compile(r"(?:My ?Drive[/\\]+|\bgdrive(?:-work)?:)(?P<folder>[A-Za-z0-9][\w.-]*)")
# The owner's own folder for sign-in files (YouTube cookies). It stays apart from CommunityOne, which may be shared.
ALLOWED = {"CommunityOne", "secrets-collab"}
# Reviews record what was checked on the day, so they keep the old paths.
SKIP = ("pull_requests/",)


def drive_folders_outside_communityone(text: str) -> list[str]:
    return [m.group(0) for m in DRIVE_PATH.finditer(text) if m.group("folder") not in ALLOWED]


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ('"/content/drive/MyDrive/open-navigator/crawl"', ["MyDrive/open-navigator"]),
        ("/mnt/i/My Drive/open-navigator-backups", ["My Drive/open-navigator-backups"]),
        (r"I:\My Drive\open-navigator-backups", [r"My Drive\open-navigator-backups"]),
        ("gdrive-work:open-navigator-backups/db", ["gdrive-work:open-navigator-backups"]),
        ("/content/drive/MyDrive/CommunityOne/open-navigator/crawl", []),
        ("gdrive:CommunityOne/youtube_audio", []),
        ("/mnt/g/My Drive", []),
    ],
)
def test_the_check_tells_the_two_apart(text: str, bad: list[str]) -> None:
    assert drive_folders_outside_communityone(text) == bad


def test_no_tracked_file_names_a_drive_folder_outside_communityone() -> None:
    listed = subprocess.run(
        ["git", "grep", "-lIE", r"My ?Drive[/\\]|gdrive(-work)?:"],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode not in (0, 1):
        pytest.skip(f"not a git checkout: {listed.stderr.strip()}")
    me = Path(__file__).relative_to(REPO).as_posix()
    found = {
        name: bad
        for name in listed.stdout.splitlines()
        if name != me and not name.startswith(SKIP)
        and (bad := drive_folders_outside_communityone((REPO / name).read_text(encoding="utf-8")))
    }
    assert not found, f"Put these Drive paths under My Drive/CommunityOne/ (AGENTS.md): {found}"
