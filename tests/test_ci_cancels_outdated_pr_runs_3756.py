"""A new push to a PR cancels that PR's older checks; main, release and deploy runs are never cancelled (#3756)."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci-build-test.yml"


def _concurrency() -> dict:
    return yaml.safe_load(WORKFLOW.read_text())["concurrency"]


def test_runs_are_grouped_by_pr_and_every_other_run_stands_alone() -> None:
    group = _concurrency()["group"]
    assert "github.event.pull_request.number || github.run_id" in group


def test_only_pull_request_runs_are_cancelled() -> None:
    cancel = _concurrency()["cancel-in-progress"]
    assert cancel == "${{ github.event_name == 'pull_request' }}"
