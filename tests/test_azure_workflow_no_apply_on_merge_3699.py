"""A merge never applies Terraform: the Azure workflow applies only on a manual run with ``apply`` ticked (#3699)."""

from pathlib import Path

import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[1]
    / ".github"
    / "workflows"
    / "azure-subscriptions.yml"
)


def _config() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())


def test_every_apply_step_needs_a_manual_run_with_apply_ticked() -> None:
    steps = [step for job in _config()["jobs"].values() for step in job["steps"]]
    applies = [step for step in steps if "terraform apply" in step.get("run", "")]
    assert len(applies) == 1
    conditions = [part.strip() for part in applies[0]["if"].split("&&")]
    assert "github.event_name == 'workflow_dispatch'" in conditions
    assert "inputs.apply" in conditions
    assert "||" not in applies[0]["if"]


def test_apply_is_off_by_default() -> None:
    triggers = _config()[True]  # YAML reads the bare key `on` as the boolean true
    assert triggers["workflow_dispatch"]["inputs"]["apply"]["default"] is False
