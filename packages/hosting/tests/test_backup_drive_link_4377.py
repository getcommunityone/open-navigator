"""``ln -sfn`` into the tracked backups dir nests a link; preflight must catch it (#4377)."""

from __future__ import annotations

from pathlib import Path

from hosting.backup.drive_link import (
    attach_plan,
    drive_target,
    ln_sfn_would_nest,
    nested_mistake_links,
    old_drive_target,
    path_is_under_mnt,
    preflight_failure,
)


def test_ln_sfn_nests_inside_tracked_directory(tmp_path: Path) -> None:
    backup = tmp_path / "open-navigator-backups"
    backup.mkdir()
    (backup / "README.md").write_text("local\n", encoding="utf-8")
    drive = tmp_path / "My Drive" / "CommunityOne" / "open-navigator-backups"
    drive.mkdir(parents=True)

    assert ln_sfn_would_nest(backup) is True

    # Reproduce the bug: ln -sfn into an existing directory creates a nested link.
    nested = backup / "open-navigator-backups"
    nested.symlink_to(drive)
    assert nested.is_symlink()
    assert nested.resolve() == drive.resolve()
    # The directory itself is still local — dumps here never reach Drive.
    assert backup.is_dir() and not backup.is_symlink()
    assert nested_mistake_links(backup) == [nested]


def test_drive_target_is_under_communityone(tmp_path: Path) -> None:
    my_drive = tmp_path / "My Drive"
    assert drive_target(my_drive) == my_drive / "CommunityOne" / "open-navigator-backups"
    assert old_drive_target(my_drive) == my_drive / "open-navigator-backups"


def test_path_is_under_mnt() -> None:
    assert path_is_under_mnt(Path("/mnt/i/My Drive/CommunityOne/open-navigator-backups"))
    assert not path_is_under_mnt(Path("/home/ubuntu/open-navigator/open-navigator-backups"))
    assert not path_is_under_mnt(Path("/mnt/too-long/foo"))


def test_preflight_rejects_local_directory(tmp_path: Path) -> None:
    backup = tmp_path / "open-navigator-backups"
    backup.mkdir()
    msg = preflight_failure(backup, is_mountpoint=False)
    assert msg is not None
    assert "local directory" in msg
    assert "setup-backup-drive" in msg


def test_preflight_accepts_bind_mount(tmp_path: Path) -> None:
    backup = tmp_path / "open-navigator-backups"
    backup.mkdir()
    assert preflight_failure(backup, is_mountpoint=True) is None


def test_preflight_accepts_symlink_to_mnt(tmp_path: Path) -> None:
    backup = tmp_path / "open-navigator-backups"
    # Symlink whose text starts with /mnt/i — resolve may fail off-WSL; check readlink path.
    backup.symlink_to("/mnt/i/My Drive/CommunityOne/open-navigator-backups")
    # exists() may be false without the mount; treat as OK once under /mnt.
    msg = preflight_failure(backup, is_mountpoint=False)
    # Either None (target exists) or a "does not resolve / Drive letter" message — never "local directory".
    assert msg is None or "Drive letter" in msg or "does not resolve" in msg
    assert msg is None or "local directory" not in msg


def test_attach_plan_uses_bind_mount_not_ln(tmp_path: Path) -> None:
    backup = tmp_path / "open-navigator-backups"
    backup.mkdir()
    nested = backup / "open-navigator-backups"
    nested.symlink_to(tmp_path / "drive-folder")
    drive = tmp_path / "My Drive" / "CommunityOne" / "open-navigator-backups"
    plan = attach_plan(backup, drive)
    joined = "\n".join(plan)
    assert "mount --bind" in joined
    assert "ln -sfn" not in joined
    assert f'rm -f "{nested}"' in joined
