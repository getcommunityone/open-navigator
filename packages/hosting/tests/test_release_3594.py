"""hosting.release: version parsing, notes grouping and the CI guard (#3594)."""

from __future__ import annotations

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


# The tag, freeze and patch guards run against a throwaway git repo in test_release_freeze_3597.py.


def test_main_returns_1_on_a_refusal() -> None:
    assert release.main(["notes", "1.0"]) == 1
