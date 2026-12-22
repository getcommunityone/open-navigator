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


def test_no_script_applies_terraform_and_discover_resources_are_off_by_default() -> None:
    """Only the owner applies, after seeing the plan (#5062)."""
    root = WORKFLOW.parents[2]
    scripts = [f for f in root.glob("scripts/**/*.sh") if f.is_file()]
    assert scripts
    offenders = [str(f.relative_to(root)) for f in scripts if "-auto-approve" in f.read_text()]
    assert offenders == []

    services = root / "infra" / "azure" / "services"
    blocks = (services / "discover_offload.tf").read_text().split('\nresource "')[1:]
    assert len(blocks) == 5
    assert all("local.discover_offload_count" in block for block in blocks)
    variable = (services / "variables.tf").read_text().split('variable "discover_offload_image"')[1]
    assert 'default     = ""' in variable.split("\n}")[0]
