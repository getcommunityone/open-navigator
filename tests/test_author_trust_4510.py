"""Trusted author gate (#4510): outside authors need the owner's `external-approved` label."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "author_trust.py"
WORKFLOW = ROOT / ".github" / "workflows" / "author-trust.yml"


@pytest.fixture(scope="module")
def at():
    spec = importlib.util.spec_from_file_location("author_trust", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OWNER = {"jcbowyer"}


@pytest.mark.parametrize("assoc", ["OWNER", "MEMBER", "COLLABORATOR", "member"])
def test_members_pass(at, assoc):
    ok, _ = at.decide(assoc, "User", [], OWNER)
    assert ok


@pytest.mark.parametrize("login", ["jcbowyer", "JCBowyer"])
def test_trusted_approver_passes_as_author_4591(at, login):
    """#4591: the owner shows as CONTRIBUTOR while their org membership is private; they are still trusted."""
    ok, reason = at.decide("CONTRIBUTOR", "User", [], OWNER, login)
    assert ok and "trusted approver" in reason


def test_other_contributor_still_fails_4591(at):
    ok, _ = at.decide("CONTRIBUTOR", "User", [], OWNER, "someone-else")
    assert not ok


def test_rest_association_replaces_private_contributor_4598(at):
    assert at.resolved_association("CONTRIBUTOR", "MEMBER") == "MEMBER"
    assert at.resolved_association("NONE", "COLLABORATOR") == "COLLABORATOR"
    ok, reason = at.decide(at.resolved_association("CONTRIBUTOR", "MEMBER"), "User", [], OWNER, "org-member")
    assert ok and "MEMBER" in reason


def test_rest_contributor_still_fails_4598(at):
    assoc = at.resolved_association("CONTRIBUTOR", "CONTRIBUTOR")
    ok, reason = at.decide(assoc, "User", [], OWNER, "someone-else")
    assert not ok
    assert "external-approved" in reason


def test_trusted_event_association_is_kept_4598(at):
    assert at.resolved_association("MEMBER", "CONTRIBUTOR") == "MEMBER"


def test_main_asks_rest_when_event_says_contributor_4598(at, tmp_path, monkeypatch, capsys):
    event = tmp_path / "event.json"
    event.write_text(
        '{"pull_request":{"number":12,"author_association":"CONTRIBUTOR","user":{"login":"org-member","type":"User"}}}',
        encoding="utf-8",
    )
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_REPOSITORY", "getcommunityone/open-navigator")
    monkeypatch.setenv("TRUSTED_APPROVERS", "jcbowyer")
    monkeypatch.setattr(at, "_pr_association", lambda repo, number: "MEMBER")
    monkeypatch.setattr(at, "_label_adders", lambda repo, number: [])
    assert at.main() == 0
    assert "PASS:" in capsys.readouterr().out


def test_main_outside_author_still_fails_after_rest_4598(at, tmp_path, monkeypatch, capsys):
    event = tmp_path / "event.json"
    event.write_text(
        '{"pull_request":{"number":13,"author_association":"CONTRIBUTOR","user":{"login":"someone-else","type":"User"}}}',
        encoding="utf-8",
    )
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_REPOSITORY", "getcommunityone/open-navigator")
    monkeypatch.setenv("TRUSTED_APPROVERS", "jcbowyer")
    monkeypatch.setattr(at, "_pr_association", lambda repo, number: "CONTRIBUTOR")
    monkeypatch.setattr(at, "_label_adders", lambda repo, number: [])
    assert at.main() == 1
    assert "FAIL:" in capsys.readouterr().out


def test_bot_passes(at):
    ok, reason = at.decide("NONE", "Bot", [], OWNER)
    assert ok and "bot" in reason


@pytest.mark.parametrize(
    "assoc", ["CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER", "NONE"]
)
def test_outside_author_fails(at, assoc):
    ok, reason = at.decide(assoc, "User", [], OWNER)
    assert not ok
    assert "external-approved" in reason


def test_outside_author_passes_with_owner_label(at):
    ok, reason = at.decide("CONTRIBUTOR", "User", ["JCBowyer"], OWNER)
    assert ok and "approved" in reason


def test_label_added_by_someone_else_does_not_count(at):
    ok, reason = at.decide("CONTRIBUTOR", "User", ["BrunoZoqbi"], OWNER)
    assert not ok and "not a trusted approver" in reason


def test_workflow_never_runs_the_pr_code():
    wf = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    on = wf.get("on") or wf.get(True)  # PyYAML reads the key `on` as True
    assert "pull_request_target" in on
    assert "pull_request" not in on
    assert set(on["pull_request_target"]["types"]) >= {
        "opened",
        "synchronize",
        "labeled",
        "unlabeled",
    }
    assert all(v == "read" for v in wf["permissions"].values())
    steps = wf["jobs"]["trusted-author"]["steps"]
    checkout = next(
        s for s in steps if str(s.get("uses", "")).startswith("actions/checkout")
    )
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.base.sha }}"
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "head.sha" not in text and "head_ref" not in text and "head.ref" not in text
    assert wf["jobs"]["trusted-author"]["name"] == "Trusted author"
