"""Attach Google Drive backups without nesting a symlink inside the tracked dir (#4377).

``open-navigator-backups/`` is a real, tracked directory (README only; dumps gitignored)
so pytest collection does not hit a dangling Drive symlink (#612). ``ln -sfn TARGET
open-navigator-backups`` therefore creates ``open-navigator-backups/TARGET`` *inside*
the directory and leaves dumps on the local disk while ``make setup-backup-drive``
still prints "ready".

Prefer a bind mount of the Drive folder into that directory (or set ``BACKUP_DIR`` to
the mounted Drive path). Never replace the directory with a symlink to an unmounted
Drive path.
"""

from __future__ import annotations

import os
from pathlib import Path

DRIVE_RELATIVE = Path("CommunityOne") / "open-navigator-backups"
OLD_DRIVE_RELATIVE = Path("open-navigator-backups")


def drive_target(my_drive: Path) -> Path:
    """Canonical Drive folder: ``My Drive/CommunityOne/open-navigator-backups``."""
    return Path(my_drive) / DRIVE_RELATIVE


def old_drive_target(my_drive: Path) -> Path:
    """Pre-#622 path at the top of My Drive (must be moved into CommunityOne)."""
    return Path(my_drive) / OLD_DRIVE_RELATIVE


def ln_sfn_would_nest(backup_dir: Path) -> bool:
    """True when ``ln -sfn … backup_dir`` would create a link *inside* backup_dir.

    That happens whenever ``backup_dir`` already exists as a real directory (the
    tracked ``open-navigator-backups/`` case).
    """
    return backup_dir.exists() and backup_dir.is_dir() and not backup_dir.is_symlink()


def path_is_under_mnt(path: Path) -> bool:
    """True when ``path`` resolves under ``/mnt/<letter>/…`` (WSL Drive mount)."""
    try:
        resolved = path.resolve()
    except OSError:
        return False
    parts = resolved.parts
    return len(parts) >= 3 and parts[0] == "/" and parts[1] == "mnt" and len(parts[2]) == 1


def nested_mistake_links(backup_dir: Path) -> list[Path]:
    """Symlinks left inside ``backup_dir`` by a broken ``ln -sfn`` (#4377)."""
    if not backup_dir.is_dir() or backup_dir.is_symlink():
        return []
    found: list[Path] = []
    for child in backup_dir.iterdir():
        if child.is_symlink():
            found.append(child)
    return found


def preflight_failure(backup_dir: Path, *, is_mountpoint: bool | None = None) -> str | None:
    """Return an error message when dumps would stay on the local disk, else None.

    ``is_mountpoint`` is injected in tests; when omitted, uses ``os.path.ismount``.
    """
    if is_mountpoint is None:
        is_mountpoint = os.path.ismount(backup_dir)

    # Check symlink before exists(): a dangling Drive link must not look "missing".
    if backup_dir.is_symlink():
        try:
            target = Path(os.readlink(backup_dir))
        except OSError as err:
            return f"{backup_dir} is a broken symlink ({err})."
        resolved = target if target.is_absolute() else backup_dir.parent / target
        if not path_is_under_mnt(resolved):
            return (
                f"{backup_dir} points at {target}, which is not under /mnt/<letter>. "
                "Point it at the Google Drive folder or run make setup-backup-drive."
            )
        if not backup_dir.exists():
            return (
                f"{backup_dir} → {target} does not resolve. Is the Drive letter mounted?"
            )
        return None

    if not backup_dir.exists():
        return (
            f"{backup_dir} does not exist. Run: make setup-backup-drive "
            "(or set BACKUP_DIR to your mounted Drive folder)."
        )

    if is_mountpoint:
        return None

    if backup_dir.is_dir():
        return (
            f"{backup_dir} is a local directory, not the Drive folder. "
            "Dumps would stay on this machine. Run: make setup-backup-drive "
            "(bind-mounts My Drive/CommunityOne/open-navigator-backups into it), "
            "or set BACKUP_DIR to the mounted Drive path."
        )

    return f"{backup_dir} is not a directory."


def attach_plan(backup_dir: Path, drive_target_path: Path) -> list[str]:
    """Shell steps to attach ``drive_target_path`` into ``backup_dir`` without nesting."""
    steps: list[str] = []
    steps.append(f'mkdir -p "{drive_target_path}"')
    for mistake in nested_mistake_links(backup_dir):
        steps.append(f'rm -f "{mistake}"')
    if backup_dir.is_symlink():
        steps.append(f'rm -f "{backup_dir}"')
        steps.append(f'mkdir -p "{backup_dir}"')
    elif not backup_dir.exists():
        steps.append(f'mkdir -p "{backup_dir}"')
    # Bind mount hides local README while Drive is attached; umount restores it.
    steps.append(f'sudo mount --bind "{drive_target_path}" "{backup_dir}"')
    return steps
