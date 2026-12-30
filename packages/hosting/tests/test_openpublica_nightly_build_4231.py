"""hosting.openpublica_nightly_build: named models, skip when the dbt lock is busy (#4231)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hosting import dbt_guard, openpublica_nightly_build as opb


def test_nightly_models_are_named_without_plus():
    assert "+" not in "".join(opb.NIGHTLY_MODELS)
    assert opb.NIGHTLY_MODELS == (
        "stg_openpublica__governments",
        "stg_openpublica__meetings",
        "openpublica_jurisdiction_crosswalk",
        "int_openpublica_meeting__spoken_date",
        "int_openpublica_meeting__title_date",
        "meeting_openpublica",
        "int_openpublica_summary__bullet",
        "openpublica_meeting_vote",
        "int_openpublica_comment__speaker",
        "int_openpublica_comment__vote_candidate",
        "openpublica_meeting_comment",
        "openpublica_youtube_mirror",
        "int_openpublica_meeting__platform_date",
        "int_meeting_copy__overlap",
        "meeting_source_map",
    )
    assert opb.SEED_NAME == "openpublica_government_override"
    # Site-facing tables the owner named on #4483 must stay on the nightly list.
    for name in (
        "int_openpublica_meeting__spoken_date",
        "openpublica_meeting_comment",
        "openpublica_meeting_vote",
        "openpublica_youtube_mirror",
        "meeting_source_map",
    ):
        assert name in opb.NIGHTLY_MODELS


def test_dry_run_prints_and_exits_ok(tmp_path):
    project = tmp_path / "dbt_project"
    project.mkdir()
    (project / "dbt_project.yml").write_text("name: test\n")
    calls: list = []

    def _guard(args, *, cwd, wait_minutes):
        calls.append((list(args), Path(cwd), wait_minutes))
        return 0

    assert opb.run_nightly_build(project_dir=project, dry_run=True, run_guarded=_guard) == 0
    assert calls == []


def test_busy_lock_skips_with_exit_zero(tmp_path):
    project = tmp_path / "dbt_project"
    project.mkdir()
    (project / "dbt_project.yml").write_text("name: test\n")
    calls: list = []

    def _busy(args, *, cwd, wait_minutes):
        calls.append((list(args), wait_minutes))
        return dbt_guard.EXIT_BUSY

    assert opb.run_nightly_build(project_dir=project, wait_minutes=0.0, run_guarded=_busy) == 0
    assert calls == [(["seed", "--select", opb.SEED_NAME], 0.0)]


def test_dbt_failure_fails_the_unit(tmp_path):
    project = tmp_path / "dbt_project"
    project.mkdir()
    (project / "dbt_project.yml").write_text("name: test\n")

    def _fail(args, *, cwd, wait_minutes):
        return 2

    assert opb.run_nightly_build(project_dir=project, run_guarded=_fail) == 1


def test_seed_then_run_named_models(tmp_path):
    project = tmp_path / "dbt_project"
    project.mkdir()
    (project / "dbt_project.yml").write_text("name: test\n")
    calls: list = []

    def _ok(args, *, cwd, wait_minutes):
        calls.append(list(args))
        assert wait_minutes == 0.0
        assert Path(cwd) == project
        return 0

    assert opb.run_nightly_build(project_dir=project, run_guarded=_ok) == 0
    assert calls == [
        ["seed", "--select", opb.SEED_NAME],
        ["run", "--select", *opb.NIGHTLY_MODELS],
    ]


def test_missing_project_fails(tmp_path):
    assert opb.run_nightly_build(project_dir=tmp_path / "nope") == 1


def test_main_dry_run(tmp_path, monkeypatch):
    project = tmp_path / "dbt_project"
    project.mkdir()
    (project / "dbt_project.yml").write_text("name: test\n")
    assert opb.main(["--dry-run", "--project-dir", str(project)]) == 0
