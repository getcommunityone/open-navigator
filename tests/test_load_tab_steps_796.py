"""#796: the "2 Load" tab. Load steps run in the same orchestrator as deploy steps, in their own group."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_ORCH = ROOT / "packages" / "hosting" / "src" / "hosting" / "deploy" / "run_deployment.py"


def _load_orchestrator():
    spec = importlib.util.spec_from_file_location("run_deployment_under_test", _ORCH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def orch():
    return _load_orchestrator()


def test_load_steps_exist_in_the_load_group(orch):
    assert orch.step_group("load-analysis") == "load"
    assert orch.step_group("dbt-gold") == "load"
    assert orch.step_group("database") == "deploy"
    assert orch.step_group("web") == "deploy"


def test_load_steps_target_the_local_warehouse_not_prod(orch):
    assert orch.STEP_DEFS["load-analysis"]["target"] == "local-warehouse"
    assert orch.STEP_DEFS["dbt-gold"]["target"] == "local-warehouse"


def test_defaults_per_group(orch):
    assert orch.DEFAULT_STEPS_BY_GROUP["load"] == [
        "dbt-staging",
        "promote-events",
        "load-analysis",
        "dbt-gold",
        "assign-questions",
        "dbt-questions",
    ]  # #827, #843, #885
    assert orch.DEFAULT_STEPS_BY_GROUP["deploy"] == ["database"]
    assert orch.DEFAULT_STEPS == ["database"]  # unchanged for existing callers


def test_available_steps_carry_their_group(orch):
    by_key = {s["key"]: s["group"] for s in orch.available_steps()}
    assert by_key == {
        "dbt-staging": "load",
        "promote-events": "load",
        "load-analysis": "load",
        "dbt-gold": "load",
        "assign-questions": "load",
        "dbt-questions": "load",
        "database": "deploy",
        "web": "deploy",
    }


def test_job_group(orch):
    assert orch.job_group(["load-analysis", "dbt-gold"]) == "load"
    assert orch.job_group(["dbt-gold"]) == "load"
    assert orch.job_group(["database"]) == "deploy"
    assert orch.job_group([]) == "deploy"


def test_load_step_argv_uses_the_loader_and_dbt_run(orch, monkeypatch):
    monkeypatch.setenv("DBT_BIN", "/opt/dbt/bin/dbt")
    load = orch._step_argv("load-analysis")
    assert load[0] == sys.executable
    assert load[1:] == ["-m", "llm.enrichment.load_analysis_cache_to_bronze"]
    gold = orch._step_argv("dbt-gold")
    # #3751: through the build lock, which runs the dbt named in the step's environment
    assert gold[:5] == [sys.executable, "-m", "hosting.dbt_guard", "--", "run"]
    assert orch._child_env()["DBT_BIN"] == "/opt/dbt/bin/dbt"
    assert "int_preferred_event_analysis+" in gold and "bronze_decisions_from_ai+" in gold
    # #836: every bronze_*_from_ai model is selected with its descendants, so no mart is built from a
    # stale or out-of-date bronze table. Adding a new one without selecting it here fails this test.
    on_disk = {
        p.stem
        for p in (ROOT / "dbt_project" / "models" / "bronze").glob("bronze_*_from_ai.sql")
        if "bronze_events_analysis_ai" in p.read_text(encoding="utf-8")  # not the empty ballot-measures placeholder
    }
    selectors = gold[gold.index("--select") + 1 :]
    selected = {tok.rstrip("+") for tok in selectors if tok.startswith("bronze_")}
    assert on_disk and selected == on_disk
    # only the two mart roots take their descendants; the others would drag in the MDM clustering
    assert [tok for tok in selectors if tok.endswith("+")] == ["int_preferred_event_analysis+", "bronze_decisions_from_ai+"]
    assert "{dbt}" not in " ".join(gold)


def test_dbt_bin_prefers_the_dbt_environment(orch, monkeypatch, tmp_path):
    monkeypatch.delenv("DBT_BIN", raising=False)
    fake_root = tmp_path
    dbt = fake_root / "dbt_project" / ".venv_dbt" / "bin" / "dbt"
    dbt.parent.mkdir(parents=True)
    dbt.write_text("#!/bin/sh\n")
    monkeypatch.setattr(orch, "_repo_root", lambda: fake_root)
    assert orch.dbt_bin() == str(dbt)


def test_dbt_bin_falls_back_to_path(orch, monkeypatch, tmp_path):
    monkeypatch.delenv("DBT_BIN", raising=False)
    monkeypatch.setattr(orch, "_repo_root", lambda: tmp_path)
    assert orch.dbt_bin() == "dbt"


def test_child_env_can_import_the_llm_package(orch):
    env = orch._child_env()
    assert str(ROOT / "packages" / "llm" / "src") in env["PYTHONPATH"].split(":")


def test_a_job_cannot_mix_load_and_deploy_steps(orch, capsys):
    with pytest.raises(SystemExit):
        orch.main(["--job-id", "t", "--steps", "load-analysis,database", "--dry-run"])
    assert "cannot run in the same job" in capsys.readouterr().err


def test_dry_run_of_a_load_job_runs_nothing(orch, tmp_path, monkeypatch):
    monkeypatch.setattr(orch, "_repo_root", lambda: tmp_path)  # logs must sit under the repo root
    rc = orch.main(
        ["--job-id", "load_test", "--steps", "load-analysis,dbt-gold", "--dry-run", "--status-dir", str(tmp_path)]
    )
    assert rc == 0
    import json

    job = json.loads((tmp_path / "load_test.json").read_text())
    assert job["group"] == "load" and job["label"].startswith("Load analysis")
    assert [s["status"] for s in job["steps"]] == ["completed", "completed"]
    log = (tmp_path / "load_test_load-analysis.log").read_text()
    assert "[dry-run] no command executed" in log


# --- #875: the dbt steps use the project's own profiles directory -------------------------------------------------


def test_dbt_profiles_dir_prefers_explicit_then_project_then_none(orch, monkeypatch, tmp_path):
    monkeypatch.setattr(orch, "_repo_root", lambda: tmp_path)
    assert orch.dbt_profiles_dir({}) is None  # no project profile: leave dbt to its own search
    (tmp_path / "dbt_project").mkdir()
    (tmp_path / "dbt_project" / "profiles.yml").write_text("open_navigator: {}\n")
    assert orch.dbt_profiles_dir({}) == str(tmp_path / "dbt_project")
    assert orch.dbt_profiles_dir({"DBT_PROFILES_DIR": " /somewhere/else "}) == "/somewhere/else"


def test_child_env_carries_the_profiles_dir(orch, monkeypatch, tmp_path):
    monkeypatch.setattr(orch, "_repo_root", lambda: tmp_path)
    monkeypatch.delenv("DBT_PROFILES_DIR", raising=False)
    assert "DBT_PROFILES_DIR" not in orch._child_env()
    (tmp_path / "dbt_project").mkdir()
    (tmp_path / "dbt_project" / "profiles.yml").write_text("open_navigator: {}\n")
    assert orch._child_env()["DBT_PROFILES_DIR"] == str(tmp_path / "dbt_project")
    monkeypatch.setenv("DBT_PROFILES_DIR", "/kept")
    assert orch._child_env()["DBT_PROFILES_DIR"] == "/kept"
