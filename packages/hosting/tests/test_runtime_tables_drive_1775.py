"""hosting.backup.runtime_tables --upload-drive (#1775): copy the dated dump into a Google Drive for Desktop folder,
skip it with a warning when it is over the daily upload limit. No database, no network, no credential."""

from __future__ import annotations

import subprocess
from datetime import date
from pathlib import Path

import pytest
from hosting.backup import runtime_tables as rt
from loguru import logger

URL = "postgresql://app:s3cret@ep-x.us-east-2.aws.neon.tech/neondb?sslmode=require"
TODAY = date(2026, 12, 16)


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, cmd, **_kw):
        if "--list" in cmd:  # reading the new dump back
            held = "".join(
                f"1; 0 1 TABLE DATA public {t} app\n" for t in rt.REQUIRED_TABLES
            )
            return subprocess.CompletedProcess(cmd, 0, stdout=held)
        self.calls.append(cmd)
        Path(cmd[cmd.index("--file") + 1]).write_bytes(b"PGDMP" * 10)
        return subprocess.CompletedProcess(cmd, 0)


@pytest.fixture()
def dirs(tmp_path: Path) -> tuple[Path, Path, Path]:
    out, drive = tmp_path / "private", tmp_path / "drive"
    out.mkdir()
    drive.mkdir()
    return out, drive, tmp_path / "repo"


@pytest.fixture()
def warnings():
    seen: list[str] = []
    sink = logger.add(lambda m: seen.append(m.record["message"]), level="WARNING")
    yield seen
    logger.remove(sink)


def _run(out: Path, drive: Path | None, repo: Path, **kw) -> tuple[Path, FakeRunner]:
    env = {"LAKEBASE_DATABASE_URL": URL}
    if drive is not None:
        env[rt.DRIVE_DIR_ENV] = str(drive)
    runner = FakeRunner()
    written = rt.run(
        "prod",
        out,
        today=TODAY,
        runner=runner,
        env=env,
        repo_root=repo,
        upload_drive=True,
        **kw,
    )
    return written, runner


def test_upload_copies_the_dump_and_prunes_only_its_own_old_drive_files(dirs) -> None:
    out, drive, repo = dirs
    old = drive / "runtime_tables_prod_2026-11-01.dump"
    kept = drive / "runtime_tables_prod_2026-12-01.dump"
    other = drive / "my notes.txt"
    for p in (old, kept, other):
        p.write_bytes(b"x")
    written, _ = _run(out, drive, repo, keep_days=30)
    copy = drive / written.name
    assert copy.read_bytes() == written.read_bytes() == b"PGDMP" * 10
    assert not old.exists() and kept.exists() and other.exists()
    assert not list(drive.glob("*.partial"))


def test_over_the_daily_limit_skips_the_upload_with_a_warning(dirs, warnings) -> None:
    out, drive, repo = dirs
    old = drive / "runtime_tables_prod_2026-11-01.dump"
    old.write_bytes(b"x")
    written, _ = _run(out, drive, repo, drive_limit_bytes=10)
    assert written.exists()  # the local dump stays
    assert not (drive / written.name).exists()
    assert old.exists()  # nothing deleted on Drive when nothing was copied
    assert any("daily upload limit" in w for w in warnings)


def test_upload_without_the_folder_setting_stops_before_dumping(dirs) -> None:
    out, _, repo = dirs
    with pytest.raises(SystemExit, match=rt.DRIVE_DIR_ENV):
        _run(out, None, repo)
    assert not list(out.iterdir())


def test_a_missing_drive_folder_stops_before_dumping(dirs, tmp_path) -> None:
    out, _, repo = dirs
    with pytest.raises(SystemExit, match="Google Drive for Desktop"):
        _run(out, tmp_path / "not-mounted", repo)
    assert not list(out.iterdir())


def test_a_drive_folder_inside_the_repository_is_refused(dirs) -> None:
    out, _, repo = dirs
    inside = repo / "backups"
    inside.mkdir(parents=True)
    with pytest.raises(SystemExit, match="inside the repository"):
        _run(out, inside, repo)


def test_dry_run_copies_nothing(dirs) -> None:
    out, drive, repo = dirs
    _, runner = _run(out, drive, repo, dry_run=True)
    assert runner.calls == [] and not list(drive.iterdir())


def test_without_the_flag_nothing_goes_to_drive(dirs) -> None:
    out, drive, repo = dirs
    rt.run("prod", out, today=TODAY, runner=FakeRunner(),
           env={"LAKEBASE_DATABASE_URL": URL, rt.DRIVE_DIR_ENV: str(drive)}, repo_root=repo)  # fmt: skip
    assert not list(drive.iterdir())


def test_the_limit_is_750_gb() -> None:
    assert rt.DRIVE_DAILY_LIMIT_BYTES == 750_000_000_000
