"""hosting.backup.runtime_tables (#1775): a dated dump of only the tables the running app writes, kept N days."""

from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

import pytest
from hosting.backup import runtime_tables as rt
from hosting.neon.sync_public_to_neon import RUNTIME_OWNED

URL = (
    "postgresql://app:s3cret@ep-x-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
)
TODAY = date(2026, 12, 16)


class FakeRunner:
    def __init__(self, returncode: int = 0, held=rt.REQUIRED_TABLES) -> None:
        self.returncode = returncode
        self.held = held
        self.env: dict[str, str] = {}
        self.calls: list[list[str]] = []

    def __call__(self, cmd, env=None, **_kw):
        if "--list" in cmd:  # reading the new dump back
            held = "".join(f"1; 0 1 TABLE DATA public {t} app\n" for t in self.held)
            return subprocess.CompletedProcess(cmd, 0, stdout=held)
        self.calls.append(cmd)
        self.env = env or {}
        if self.returncode == 0:
            Path(cmd[cmd.index("--file") + 1]).write_bytes(b"PGDMP")
        return subprocess.CompletedProcess(cmd, self.returncode)


def test_the_table_list_is_runtime_owned_so_the_two_cannot_drift():
    assert rt.runtime_tables() == sorted(RUNTIME_OWNED)
    assert {
        "stance_response",
        "stance_choice_response",
        "user",
        "contact_submission",
    } <= set(rt.runtime_tables())


def test_dump_command_names_only_runtime_tables_and_reads_only():
    cmd = rt.dump_command("postgresql://h/db", Path("/x/out.dump"))
    tables = [cmd[i + 1] for i, a in enumerate(cmd) if a == "--table"]
    assert tables == [f'public."{t}"' for t in sorted(RUNTIME_OWNED)]
    assert "-Fc" in cmd and "--no-owner" in cmd and "--no-privileges" in cmd
    assert not any(
        a in cmd for a in ("--clean", "--create")
    )  # a dump, nothing that writes


def test_target_reads_its_env_and_swaps_the_pooler_host():
    url = rt.resolve_url("prod", None, {"LAKEBASE_DATABASE_URL": URL})
    assert "-pooler" not in url and url.startswith("postgresql://app:")
    with pytest.raises(SystemExit, match="NEON_DATABASE_URL_DEV is not set"):
        rt.resolve_url("dev", None, {"NEON_DATABASE_URL": URL})


def test_redact_hides_the_password():
    assert "s3cret" not in rt.redact(URL) and ":***@" in rt.redact(URL)


def test_refuses_a_folder_inside_the_repository(tmp_path):
    with pytest.raises(SystemExit, match="inside the repository"):
        rt.check_out_dir(tmp_path / "backups", repo_root=tmp_path)
    assert (
        rt.check_out_dir(tmp_path / "elsewhere", repo_root=tmp_path / "repo")
        == (tmp_path / "elsewhere").resolve()
    )


def test_run_writes_a_dated_file_and_prunes_only_its_own_old_files(tmp_path):
    out = tmp_path / "private"
    out.mkdir()
    old = out / "runtime_tables_prod_2026-11-01.dump"
    kept = out / "runtime_tables_prod_2026-11-20.dump"
    other = out / "neon_serving_v1_20261101_abc.dump"  # not ours: never touched
    for p in (old, kept, other):
        p.write_bytes(b"x")
    runner = FakeRunner()
    written = rt.run(
        "prod",
        out,
        keep_days=30,
        today=TODAY,
        runner=runner,
        env={"LAKEBASE_DATABASE_URL": URL},
        repo_root=tmp_path / "repo",
    )
    assert (
        written.name == "runtime_tables_prod_2026-12-16.dump"
        and written.read_bytes() == b"PGDMP"
    )
    assert not old.exists() and kept.exists() and other.exists()
    assert not list(out.glob("*.partial"))


def test_failed_dump_writes_nothing_and_deletes_nothing(tmp_path):
    out = tmp_path / "private"
    out.mkdir()
    old = out / "runtime_tables_prod_2026-01-01.dump"
    old.write_bytes(b"x")
    with pytest.raises(SystemExit, match="pg_dump failed"):
        rt.run(
            "prod",
            out,
            today=TODAY,
            runner=FakeRunner(1),
            env={"LAKEBASE_DATABASE_URL": URL},
            repo_root=tmp_path / "r",
        )
    assert old.exists() and not (out / "runtime_tables_prod_2026-12-16.dump").exists()
    assert not list(out.glob("*.partial"))


def test_dry_run_runs_nothing_and_deletes_nothing(tmp_path):
    out = tmp_path / "private"
    out.mkdir()
    old = out / "runtime_tables_dev_2026-01-01.dump"
    old.write_bytes(b"x")
    runner = FakeRunner()
    rt.run(
        "dev",
        out,
        dry_run=True,
        today=TODAY,
        runner=runner,
        env={"NEON_DATABASE_URL_DEV": URL},
        repo_root=tmp_path / "r",
    )
    assert runner.calls == [] and old.exists()


def test_keep_days_must_be_positive(tmp_path):
    with pytest.raises(ValueError):
        rt.expired_files(tmp_path, 0, TODAY, "prod")


def test_prod_is_the_live_database_and_never_falls_back_to_the_old_one():
    with pytest.raises(SystemExit, match="LAKEBASE_DATABASE_URL is not set"):
        rt.resolve_url("prod", None, {"NEON_DATABASE_URL": URL})


def test_the_newest_installed_pg_dump_is_used(tmp_path):
    assert rt.newest_pg_dump(tmp_path) == "pg_dump"
    for version in ("9", "16", "17"):
        (tmp_path / version / "bin").mkdir(parents=True)
        (tmp_path / version / "bin" / "pg_dump").touch()
    assert rt.newest_pg_dump(tmp_path) == str(tmp_path / "17" / "bin" / "pg_dump")


class FakeRclone:
    """An rclone folder in memory. ``short`` stores one byte less than it was given."""

    def __init__(self, names=(), short=False):
        self.files = {n: 1 for n in names}
        self.short = short
        self.calls = []

    def __call__(self, args):
        self.calls.append(args)
        if args[0] == "copyto":
            self.files[args[2].rsplit("/", 1)[1]] = (
                Path(args[1]).stat().st_size - self.short
            )
        elif args[:2] == ["lsjson", "--stat"]:
            return json.dumps({"Size": self.files[args[2].rsplit("/", 1)[1]]})
        elif args[0] == "lsjson":
            return json.dumps([{"Name": n, "Size": z} for n, z in self.files.items()])
        elif args[0] == "deletefile":
            del self.files[args[1].rsplit("/", 1)[1]]
        return ""


REMOTE = "gdrive-work:open-navigator-private"
OLD = "runtime_tables_prod_2026-11-01.dump"


def _dump(tmp_path):
    dump = tmp_path / "runtime_tables_prod_2026-12-16.dump"
    dump.write_bytes(b"PGDMP")
    return dump


def test_rclone_copy_is_checked_on_the_server_and_prunes_only_our_old_files(tmp_path):
    drive = FakeRclone([OLD, "neon_serving_v1_20261101_abc.dump"])
    rt.upload_with_rclone(
        _dump(tmp_path), REMOTE, keep_days=30, today=TODAY, rclone=drive
    )
    assert set(drive.files) == {
        "runtime_tables_prod_2026-12-16.dump",
        "neon_serving_v1_20261101_abc.dump",
    }


def test_a_short_copy_on_the_server_fails_and_deletes_nothing(tmp_path):
    drive = FakeRclone([OLD], short=True)
    with pytest.raises(SystemExit, match="not whole on Drive"):
        rt.upload_with_rclone(
            _dump(tmp_path), REMOTE, keep_days=30, today=TODAY, rclone=drive
        )
    assert OLD in drive.files


def test_a_missing_rclone_folder_stops_the_run_and_is_never_created():
    def missing(args):
        raise SystemExit("rclone lsjson failed with exit code 3.")

    with pytest.raises(SystemExit, match="lsjson failed"):
        rt.resolve_drive_dir({rt.DRIVE_DIR_ENV: REMOTE}, rclone=missing)
    drive = FakeRclone()
    assert rt.resolve_drive_dir({rt.DRIVE_DIR_ENV: REMOTE}, rclone=drive) == REMOTE
    assert drive.calls == [["lsjson", REMOTE]]


def test_a_failed_run_alerts_without_the_error_text(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(
        "core_lib.job_watch.send_ntfy",
        lambda title, text, urgent: sent.append((title, text)) or True,
    )
    monkeypatch.delenv("LAKEBASE_DATABASE_URL", raising=False)
    monkeypatch.delenv(rt.DRIVE_DIR_ENV, raising=False)
    args = ["--target", "prod", "--out", str(tmp_path / "o"), "--upload-drive-if-set"]
    with pytest.raises(SystemExit, match="LAKEBASE_DATABASE_URL is not set"):
        rt.main(args)
    assert sent == []
    with pytest.raises(SystemExit):
        rt.main([*args, "--alert"])
    assert len(sent) == 1 and "LAKEBASE" not in sent[0][1]


def test_the_timer_runs_the_live_backup_daily_outside_the_repository():
    units = Path(rt.__file__).resolve().parents[3] / "systemd"
    service = (units / "runtime-backup.service").read_text()
    for part in ("--target prod", "--keep-days 30", "--alert", "--upload-drive-if-set"):
        assert part in service
    assert "--out %h/projects/open-navigator-private-backup/runtime" in service
    timer = (units / "runtime-backup.timer").read_text()
    assert "OnCalendar=*-*-* 12:20:00" in timer and "Persistent=true" in timer


def _run_prod(tmp_path, runner):
    out = tmp_path / "private"
    out.mkdir(exist_ok=True)
    return rt.run(
        "prod",
        out,
        today=TODAY,
        runner=runner,
        env={"LAKEBASE_DATABASE_URL": URL},
        repo_root=tmp_path / "repo",
    )


def test_a_live_dump_without_a_required_table_fails_and_deletes_nothing(tmp_path):
    out = tmp_path / "private"
    out.mkdir()
    (out / OLD).write_bytes(b"x")
    runner = FakeRunner(held=rt.REQUIRED_TABLES - {"stance_response"})
    with pytest.raises(SystemExit, match="has no stance_response"):
        _run_prod(tmp_path, runner)
    assert [p.name for p in out.iterdir()] == [OLD]


def test_every_required_table_is_one_the_app_owns():
    assert rt.REQUIRED_TABLES <= RUNTIME_OWNED


def test_a_hang_or_a_stop_leaves_no_part_written_file(tmp_path):
    for stop in (subprocess.TimeoutExpired("pg_dump", 1), SystemExit("Stopped")):

        def hang(cmd, _stop=stop, **_kw):
            Path(cmd[cmd.index("--file") + 1]).write_bytes(b"half")
            raise _stop

        with pytest.raises(type(stop)):
            _run_prod(tmp_path, hang)
        assert not list((tmp_path / "private").iterdir())


def test_a_dev_dump_never_deletes_the_live_sites(tmp_path):
    (tmp_path / OLD).write_bytes(b"x")
    assert rt.expired_files(tmp_path, 30, TODAY, "dev") == []
    assert [p.name for p in rt.expired_files(tmp_path, 30, TODAY, "prod")] == [OLD]


def test_the_password_is_not_on_the_command_line(tmp_path):
    runner = FakeRunner()
    _run_prod(tmp_path, runner)
    assert not any("s3cret" in part for part in runner.calls[0])
    assert runner.env["PGPASSWORD"] == "s3cret"
    assert rt.split_password("postgresql://a:p%40s@h/db") == (
        "postgresql://a@h/db",
        {"PGPASSWORD": "p@s"},
    )
