"""The GitHub workflow that updates the dev site, and the identity it signs in as (#4177)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from hosting.azure import dev_site

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "dev-site-ship.yml"
WORKFLOW_TEXT = WORKFLOW_PATH.read_text()
WORKFLOW = yaml.safe_load(WORKFLOW_TEXT)
TF = (ROOT / "infra" / "azure" / "services" / "dev_site_ship.tf").read_text()
JOB = WORKFLOW["jobs"]["ship"]


def _run_scripts() -> list[str]:
    return [step["run"] for step in JOB["steps"] if "run" in step]


def test_names_match_the_update_tool():
    env = WORKFLOW["env"]
    assert env["REGISTRY"] == dev_site.REGISTRY
    assert env["APP"] == dev_site.APP
    assert env["RESOURCE_GROUP"] == dev_site.RESOURCE_GROUP
    assert f"{env['LOGIN_SERVER']}/{env['REPOSITORY']}" == dev_site.REPOSITORY


def test_the_image_tag_is_the_one_the_update_tool_makes():
    assert "git rev-parse --short=9 HEAD" in WORKFLOW_TEXT
    assert "--short=9" in Path(dev_site.__file__).read_text()
    assert 'APP_VERSION="dev-$TAG"' in WORKFLOW_TEXT


def test_it_signs_in_with_oidc_and_stores_no_secret():
    # PyYAML reads the bare key `on` as True.
    assert WORKFLOW["permissions"]["id-token"] == "write"
    assert "secrets." not in WORKFLOW_TEXT
    login = next(
        step
        for step in JOB["steps"]
        if str(step.get("uses", "")).startswith("azure/login@")
    )
    assert set(login["with"]) == {"client-id", "tenant-id", "subscription-id"}


def test_only_the_nonprod_environment_can_sign_in():
    assert JOB["environment"] == "nonprod"
    subject = re.search(r'dev_site_ship_subject\s*=\s*"([^"]+)"', TF).group(1)
    assert subject == "repo:getcommunityone/open-navigator:environment:nonprod"
    assert 'issuer              = "https://token.actions.githubusercontent.com"' in TF


def test_the_identity_reaches_only_the_registry_the_dev_app_and_its_environment():
    scopes = re.findall(r"^\s*scope\s*=\s*(\S+)", TF, flags=re.MULTILINE)
    assert sorted(scopes) == sorted(
        [
            "azurerm_container_registry.main.id",
            "azurerm_container_app.dev_site.id",
            "azurerm_container_app_environment.main.id",  # the custom role's own scope
            "azurerm_container_app_environment.main.id",  # its assignment
        ]
    )
    roles = re.findall(r'role_definition_name\s*=\s*"([^"]+)"', TF)
    assert sorted(roles) == ["AcrPush", "Contributor"]
    actions = re.findall(r"actions\s*=\s*\[([^\]]*)\]", TF)
    assert actions == ['"Microsoft.App/managedEnvironments/join/action"']


def test_it_runs_on_demand_one_at_a_time():
    assert set(WORKFLOW[True]) == {"workflow_dispatch"}
    assert WORKFLOW["concurrency"]["cancel-in-progress"] is False


def test_the_branch_name_never_reaches_a_shell_script_directly():
    for script in _run_scripts():
        assert "${{ inputs." not in script


def test_it_never_touches_the_live_site():
    lowered = WORKFLOW_TEXT.lower()
    assert "huggingface.co" not in lowered
    assert "hf auth" not in lowered
    assert "--image" in WORKFLOW_TEXT and dev_site.APP in WORKFLOW_TEXT


def test_it_waits_for_the_new_version():
    script = next(s for s in _run_scripts() if "/api/health" in s)
    assert 'want="dev-$TAG"' in script
    assert "exit 1" in script


def test_it_is_called_an_update_and_the_old_command_still_works(monkeypatch):
    """Shipping means production (AGENTS.md, #5355). `ship` stays as the command's old name."""
    assert WORKFLOW["name"] == "Update the dev site"
    calls: list[str] = []
    monkeypatch.setattr(dev_site, "update", calls.append)
    monkeypatch.setattr(dev_site, "repo_root", lambda: ROOT)
    for step in ("update", "ship"):
        assert dev_site.main([step, "--tag", step]) == 0
    assert calls == ["update", "ship"]
