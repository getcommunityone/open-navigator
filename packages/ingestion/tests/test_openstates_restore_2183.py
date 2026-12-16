"""#2183: ``python -m ingestion.openstates.restore`` with a fake runner and fake disk (nothing is restored)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from ingestion.openstates import restore as r

SERVER = "postgresql://postgres:s3cret@localhost:5433/openstates"


class FakeRunner:
    def __init__(
        self,
        counts: dict[str, dict[str, int]] | None = None,
        exists: bool = False,
        fail_on: str | None = None,
    ):
        self.calls: list[list[str]] = []
        self.counts = counts or {}
        self.exists = exists
        self.fail_on = fail_on

    def __call__(self, argv):
        argv = list(argv)
        self.calls.append(argv)
        if self.fail_on and any(self.fail_on in a for a in argv):
            raise subprocess.CalledProcessError(1, argv)
        sql = argv[-1] if argv[0] == "psql" else ""
        if "pg_database" in sql:
            return "1\n" if self.exists else ""
        if sql.startswith("SELECT count(*)"):
            db = next(a for a in argv if "://" in a).rsplit("/", 1)[-1]
            table = sql.rsplit(".", 1)[-1]
            return f"{self.counts.get(db, {}).get(table, 0)}\n"
        return ""


@pytest.fixture()
def dumps(tmp_path: Path) -> Path:
    for name in ("2026-12-schema.pgdump", "2026-12-public.pgdump"):
        (tmp_path / name).write_bytes(b"PGDMP")
    return tmp_path


def _plan(dumps: Path, **kw) -> r.RestorePlan:
    return r.build_plan(
        "2026-12", server_url=SERVER, dump_dir=dumps, current_url=SERVER, **kw
    )


FULL = {t: 1000 for t in r.CHECK_TABLES}


def test_names_and_masking() -> None:
    assert r.default_target("2026-12") == "openstates_2026_12"
    assert r.mask(SERVER) == "postgresql://postgres:***@localhost:5433/openstates"
    assert r.with_database(SERVER, "x").endswith("/x")
    with pytest.raises(r.RestoreRefused):
        r.default_target("2026-13")
    with pytest.raises(r.RestoreRefused):
        r.build_plan(
            "2026-12", server_url=SERVER, target_db="openstates; DROP DATABASE x"
        )
    with pytest.raises(r.RestoreRefused):
        r.build_plan(
            "2026-12",
            server_url=SERVER,
            target_db="openstates_2026_12",
            current_url=with_db("openstates_2026_12"),
        )


def with_db(name: str) -> str:
    return r.with_database(SERVER, name)


def test_happy_path_restores_side_by_side_and_repoints(
    dumps: Path, tmp_path: Path
) -> None:
    env = tmp_path / ".env"
    env.write_text(f"OTHER=1\nOPENSTATES_DATABASE_URL={SERVER}\n", encoding="utf-8")
    runner = FakeRunner(
        counts={
            "openstates": FULL,
            "openstates_2026_12": {t: 1010 for t in r.CHECK_TABLES},
        }
    )
    plan = r.restore(_plan(dumps), runner, disk_free=lambda _p: 100.0, env_file=env)
    assert plan.counts["opencivicdata_bill"] == 1010
    programs = [c[0] for c in runner.calls]
    assert "pg_restore" in programs
    create = next(c for c in runner.calls if any("CREATE DATABASE" in a for a in c))
    assert create[-1] == 'CREATE DATABASE "openstates_2026_12"'
    restores = [c for c in runner.calls if c[0] == "pg_restore"]
    assert restores[0][-1].endswith("2026-12-schema.pgdump")
    assert restores[1][-1].endswith("2026-12-public.pgdump")
    assert "--data-only" in restores[1] and "--disable-triggers" in restores[1]
    assert not any("DROP" in a for c in runner.calls for a in c)  # never drops anything
    text = env.read_text(encoding="utf-8")
    assert (
        "OPENSTATES_DATABASE_URL=postgresql://postgres:s3cret@localhost:5433/openstates_2026_12"
        in text
    )
    assert "OTHER=1" in text


def test_missing_dump_refuses_before_anything(dumps: Path) -> None:
    (dumps / "2026-12-public.pgdump").unlink()
    runner = FakeRunner()
    with pytest.raises(r.RestoreRefused, match="missing dump"):
        r.restore(_plan(dumps), runner, disk_free=lambda _p: 100.0)
    assert runner.calls == []


def test_low_disk_refuses_before_anything(dumps: Path) -> None:
    runner = FakeRunner()
    with pytest.raises(r.RestoreRefused, match="GB free"):
        r.restore(_plan(dumps, min_free_gb=40), runner, disk_free=lambda _p: 12.5)
    assert runner.calls == []


def test_existing_target_is_never_overwritten(dumps: Path) -> None:
    runner = FakeRunner(exists=True)
    with pytest.raises(r.RestoreRefused, match="already exists"):
        r.restore(_plan(dumps), runner, disk_free=lambda _p: 100.0)
    assert not any(c[0] == "pg_restore" for c in runner.calls)


def test_short_restore_does_not_repoint(dumps: Path, tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text(f"OPENSTATES_DATABASE_URL={SERVER}\n", encoding="utf-8")
    short = {**FULL, "opencivicdata_bill": 500}
    runner = FakeRunner(counts={"openstates": FULL, "openstates_2026_12": short})
    with pytest.raises(r.RestoreRefused, match="opencivicdata_bill"):
        r.restore(_plan(dumps), runner, disk_free=lambda _p: 100.0, env_file=env)
    assert env.read_text(encoding="utf-8") == f"OPENSTATES_DATABASE_URL={SERVER}\n"


def test_empty_table_does_not_repoint(dumps: Path) -> None:
    runner = FakeRunner(
        counts={"openstates_2026_12": {**FULL, "opencivicdata_person": 0}}
    )
    with pytest.raises(r.RestoreRefused, match="empty"):
        r.restore(_plan(dumps), runner, disk_free=lambda _p: 100.0)


def test_repoint_env_adds_the_line_and_drops_duplicates(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    assert r.repoint_env(env, "postgresql://x/new") is None
    assert env.read_text() == "OPENSTATES_DATABASE_URL=postgresql://x/new\n"
    env.write_text(
        "export OPENSTATES_DATABASE_URL='postgresql://x/old'\nOPENSTATES_DATABASE_URL=dup\n"
    )
    assert r.repoint_env(env, "postgresql://x/new") == "postgresql://x/old"
    assert env.read_text() == "OPENSTATES_DATABASE_URL=postgresql://x/new\n"


def test_dry_run_prints_the_plan_without_the_password(
    dumps: Path, capsys, monkeypatch
) -> None:
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", SERVER)
    assert r.main(["--month", "2026-12", "--dump-dir", str(dumps), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "openstates_2026_12" in out
    assert "s3cret" not in out
    assert "***" in out


def test_cli_needs_a_server(monkeypatch) -> None:
    monkeypatch.delenv("OPENSTATES_DATABASE_URL", raising=False)
    assert r.main(["--month", "2026-12", "--dry-run"]) == 2


def test_cli_reports_a_failed_command(dumps: Path, monkeypatch) -> None:
    monkeypatch.setenv("OPENSTATES_DATABASE_URL", SERVER)
    runner = FakeRunner(counts={"openstates": FULL}, fail_on="public.pgdump")
    code = r.main(
        ["--month", "2026-12", "--dump-dir", str(dumps)],
        runner=runner,
        disk_free=lambda _p: 100.0,
    )
    assert code == 1
    assert not any("DROP" in a for c in runner.calls for a in c)


def test_month_current_is_this_utc_month():
    # The batch-jobs source passes the constant "current" (#2183), so its argv never comes from a request.
    from datetime import date

    assert r.resolve_month("current", date(2027, 1, 3)) == "2027-01"
    assert r.resolve_month("CURRENT", date(2026, 12, 31)) == "2026-12"
    assert r.resolve_month("2026-11") == "2026-11"


def test_main_dry_run_with_month_current(capsys, monkeypatch):
    monkeypatch.setattr(r, "resolve_month", lambda value, today=None: "2026-12" if value == "current" else value)
    assert r.main(["--month", "current", "--server-url", SERVER, "--dry-run"]) == 0
    assert "openstates_2026_12" in capsys.readouterr().out
