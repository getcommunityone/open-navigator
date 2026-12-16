"""The Azure workflow shows every plan in plain words and uploads no plan file holding state values (#3754).

Apply gating is #3699 / PR #3753; this test covers only the plan side.
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "azure-subscriptions.yml"


def _job() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())["jobs"]["terraform"]


def _step(name: str) -> dict:
    return next(s for s in _job()["steps"] if s.get("name") == name)


def test_plan_saves_and_summarises_in_plain_words():
    plan = _step("Plan")["run"]
    assert "terraform plan -input=false -no-color -out=tfplan" in plan
    assert 'terraform show -json tfplan > "$RUNNER_TEMP/plan.json"' in plan
    summary = _step("Plain-words summary")["run"]
    assert "python -m hosting.azure.terraform_plan_summary" in summary
    assert '>> "$GITHUB_STEP_SUMMARY"' in summary


def test_artifact_holds_only_the_summary():
    # Public repo: tfplan and plan.json hold state values (keys, connection strings) in plain text.
    upload = _step("Upload artifact terraform-plan")
    assert upload["with"]["name"] == "terraform-plan"
    assert upload["with"]["path"] == "${{ runner.temp }}/terraform-plan/"
    summary = _step("Plain-words summary")["run"]
    assert 'rm -f "$RUNNER_TEMP/plan.json"' in summary
    assert "terraform-plan/plan.json" not in WORKFLOW.read_text()


def test_pr_comment_updates_one_comment():
    script = _step("Plan summary on the PR")["with"]["script"]
    assert "<!-- terraform-plan-summary -->" in script and "updateComment" in script


def test_summary_steps_keep_the_oidc_guard():
    for name in ("Plan", "Plain-words summary", "Upload artifact terraform-plan"):
        assert _step(name)["if"].startswith("env.HAS_AZURE_OIDC == 'true'")


def test_show_json_needs_no_wrapper():
    setup = next(
        s
        for s in _job()["steps"]
        if str(s.get("uses", "")).startswith("hashicorp/setup-terraform")
    )
    assert setup["with"]["terraform_wrapper"] is False


def test_prevent_destroy_kept():
    found = sum(
        len(re.findall(r"prevent_destroy\s*=\s*true", p.read_text()))
        for p in (ROOT / "infra" / "azure").rglob("*.tf")
    )
    assert found >= 2
