"""hosting.release: version parsing, notes grouping and the CI guard (#3594)."""

from __future__ import annotations

import argparse

import pytest
from hosting import release
from hosting.release import ReleaseError, Version


def test_version_parse_and_order() -> None:
    assert str(Version.parse("v1.0.0")) == "v1.0.0"
    assert Version.parse("v1.0.0-rc.2").rc == 2
    assert Version.parse("v1.0.0-rc.3").sort_key < Version.parse("v1.0.0").sort_key < Version.parse("v1.0.1").sort_key
    assert Version.parse("v1.2.3").release_branch == "release/v1.2"
    for bad in ("1.0.0", "v1.0", "v1.0.0-beta.1", "v1.0.0-12-gabc1234", "dev"):
        with pytest.raises(ReleaseError):
            Version.parse(bad)


def test_previous_release_skips_candidates_and_later_tags() -> None:
    tags = ["v1.0.0-rc.1", "v1.0.0", "v1.0.1", "v1.1.0-rc.1", "v1.1.0", "not-a-tag"]
    assert release.previous_release(tags, "v1.1.0") == "v1.0.1"
    assert release.previous_release(tags, "v1.1.0-rc.2") == "v1.0.1"
    assert release.previous_release(tags, "v1.0.0") is None
    assert release.previous_release(tags, "v1.0.2") == "v1.0.1"


def test_latest_patch_tag() -> None:
    tags = ["v1.0.0", "v1.0.1", "v1.0.2-rc.1", "v1.1.0"]
    assert release.latest_patch_tag(tags, 1, 0) == "v1.0.1"
    assert release.latest_patch_tag(tags, 2, 0) is None


def test_group_commits_keeps_product_types_only() -> None:
    subjects = [
        "feat(api): product version on /api/version (#3594)",
        "fix(scrapers): one User-Agent for every fetcher, and a retry (#3572)",
        "perf(api): cache public routes (#3540)",
        "revert: undo the map colour change (#3500)",
        "docs(development): release process (#3594)",
        "chore(deps): bump loguru",
        "test(llm): isolate audio tests (#3582)",
        "ci: run on release branches",
        "build(azure): Terraform base (#3575)",
        "refactor(core): move helpers",
        "feat(llm): Haiku digest (#3556) (#3579)",
        "feat!: drop the v0 API",
        "Merge branch 'main'",
    ]
    g = release.group_commits(subjects)
    assert g["New"] == [
        "- api: product version on /api/version ([#3594](https://github.com/getcommunityone/open-navigator/pull/3594))",
        "- llm: Haiku digest (#3556) ([#3579](https://github.com/getcommunityone/open-navigator/pull/3579))",
        "- drop the v0 API (breaking)",
    ]
    assert len(g["Fixes"]) == 1 and "#3572" in g["Fixes"][0]
    assert len(g["Faster"]) == 1
    assert g["Reverted"] == [
        "- undo the map colour change ([#3500](https://github.com/getcommunityone/open-navigator/pull/3500))"
    ]


def test_render_notes_sections_and_honest_data_line() -> None:
    md = release.render_notes("v1.1.0", ["fix(api): a fix (#1)"], since="v1.0.0", highlights="Faster maps.\n")
    assert md.startswith("# v1.1.0\n")
    assert "Changes since v1.0.0." in md
    assert "## Highlights\n\nFaster maps." in md
    assert "## Fixes" in md and "## New" not in md and "## Faster" not in md
    assert "Data: not recorded for this release." in md
    md2 = release.render_notes("v1.1.0", [], since=None, data_version="abc", data_date="2027-02-12")
    assert "Data: copy of 2027-02-12, data_version `abc`." in md2


def test_checks_green_requires_every_required_check() -> None:
    ok_runs = [
        {"name": "Frontend Build (TypeScript + Vite)", "status": "completed", "conclusion": "success"},
        {"name": "Documentation Build (Docusaurus)", "status": "completed", "conclusion": "success"},
        {"name": "Backend Tests (Python)", "status": "completed", "conclusion": "success"},
        {"name": "API Types (OpenAPI -> TypeScript)", "status": "completed", "conclusion": "success"},
        {"name": "Docker Build Test (Full Stack)", "status": "completed", "conclusion": "skipped"},
    ]
    assert release.checks_green(ok_runs) == (True, [])
    red = [dict(r) for r in ok_runs]
    red[2]["conclusion"] = "failure"
    ok, problems = release.checks_green(red)
    assert not ok and problems == ["Backend Tests: failure"]
    ok, problems = release.checks_green(ok_runs[:3])
    assert not ok and problems == ["API Types: no run"]
    running = [dict(r) for r in ok_runs]
    running[0]["status"] = "in_progress"
    assert release.checks_green(running)[1] == ["Frontend Build: still running"]


def _fake_git(responses: dict[tuple[str, ...], str]):
    calls: list[tuple[str, ...]] = []

    def fake(*args: str, cwd=None) -> str:
        calls.append(args)
        for prefix, out in responses.items():
            if args[: len(prefix)] == prefix:
                return out
        return ""

    return fake, calls


def test_tag_refuses_dirty_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, calls = _fake_git({("tag", "--list"): "", ("status", "--porcelain"): " M api/main.py"})
    monkeypatch.setattr(release, "git", fake)
    with pytest.raises(ReleaseError, match="uncommitted"):
        release.cmd_tag(argparse.Namespace(tag="v1.0.0-rc.1", apply=True))
    assert not any(c[0] == "push" for c in calls)


def test_tag_refuses_commit_off_main(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, _ = _fake_git({("rev-parse", "HEAD"): "a" * 40, ("branch", "-r"): "origin/feat/1-x"})
    monkeypatch.setattr(release, "git", fake)
    with pytest.raises(ReleaseError, match="not on origin/main"):
        release.cmd_tag(argparse.Namespace(tag="v1.0.0-rc.1", apply=True))


def test_tag_refuses_red_ci_and_dry_run_pushes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, calls = _fake_git({("rev-parse", "HEAD"): "b" * 40, ("branch", "-r"): "origin/main"})
    monkeypatch.setattr(release, "git", fake)
    monkeypatch.setattr(release, "gh", lambda *a: '{"check_runs": []}')
    with pytest.raises(ReleaseError, match="CI is not green"):
        release.cmd_tag(argparse.Namespace(tag="v1.0.0-rc.1", apply=True))
    green = [{"name": n, "status": "completed", "conclusion": "success"} for n in release.REQUIRED_CHECKS]
    monkeypatch.setattr(release, "gh", lambda *a: __import__("json").dumps({"check_runs": green}))
    assert release.cmd_tag(argparse.Namespace(tag="v1.0.0-rc.1", apply=False)) == 0
    assert not any(c[0] in ("push", "tag") and c[:2] != ("tag", "--list") for c in calls)


def test_tag_refuses_existing_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    fake, _ = _fake_git({("tag", "--list"): "v1.0.0-rc.1"})
    monkeypatch.setattr(release, "git", fake)
    with pytest.raises(ReleaseError, match="already exists"):
        release.cmd_tag(argparse.Namespace(tag="v1.0.0-rc.1", apply=True))


def test_patch_rejects_non_patch_versions() -> None:
    for tag in ("v1.1.0", "v1.0.1-rc.1"):
        with pytest.raises(ReleaseError, match="PATCH above 0"):
            release.cmd_patch(argparse.Namespace(tag=tag, pr=[1], issue=2, apply=False))


def test_main_returns_1_on_a_refusal() -> None:
    assert release.main(["notes", "1.0"]) == 1
