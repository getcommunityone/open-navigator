"""hosting.backup.runtime_tables (#1775): a dated dump of only the tables the running app writes, kept N days."""

from __future__ import annotations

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
    def __init__(self, returncode: int = 0) -> None:
        self.returncode = returncode
        self.calls: list[list[str]] = []

    def __call__(self, cmd, check=False):
        self.calls.append(cmd)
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
    url = rt.resolve_url("prod", None, {"NEON_DATABASE_URL": URL})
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
        env={"NEON_DATABASE_URL": URL},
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
            env={"NEON_DATABASE_URL": URL},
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
        rt.expired_files(tmp_path, 0, TODAY)
