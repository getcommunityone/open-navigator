"""Every change starts from a logged issue (AGENTS.md, issue #225): the PR check and the files that state the rule."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "pr_conventions.py"
PARTS = ("Problem", "Done when", "Contract", "Read first")


@pytest.fixture(scope="module")
def pc():
    spec = importlib.util.spec_from_file_location("pr_conventions", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def issue(body, created="2026-11-20T10:00:00Z", number=300):
    return {"number": number, "body": body, "created_at": created}


FULL = "## Problem\nx\n## Done when\n- y\n## Contract\n- z\n## Read first\n- w\n"


def test_a_pr_that_follows_the_rules_passes(pc):
    assert pc.check("feat/300-money-sankey", "Closes #300", issue(FULL)) == []


def test_a_cursor_cloud_agent_branch_passes(pc):
    # Cursor cloud agents must use cursor/<type>-<issue>-<slug>-c8ad (#4451).
    assert pc.check("cursor/fix-4411-job-watch-flake-c8ad", "Closes #4411", issue(FULL, number=4411)) == []
    assert pc.check("cursor/chore-4451-cursor-cloud-branches-c8ad", "Closes #4451", issue(FULL, number=4451)) == []


def test_a_cursor_cloud_branch_must_still_match_the_linked_issue(pc):
    problems = pc.check("cursor/fix-4411-job-watch-flake-c8ad", "Closes #9999", issue(FULL, number=9999))
    assert any("#4411" in p and "#9999" in p for p in problems)


def test_an_invalid_cursor_cloud_branch_fails(pc):
    problems = pc.check("cursor/job-watch-flake-c8ad", "Closes #4411", issue(FULL, number=4411))
    assert problems and "cursor/<type>-<issue>-<slug>-c8ad" in problems[0]
    problems = pc.check("cursor/fix-4411-job-watch-flake", "Closes #4411", issue(FULL, number=4411))
    assert problems  # missing -c8ad suffix


def test_branch_without_an_issue_number_fails_and_says_why(pc):
    problems = pc.check("feat/money-sankey", "Closes #300", issue(FULL))
    assert problems and "<type>/<issue>-<slug>" in problems[0]


def test_description_without_closes_or_refs_fails(pc):
    problems = pc.check("feat/300-money-sankey", "Adds the sankey.", issue(FULL))
    assert any("Closes #" in p for p in problems)


def test_refs_and_fixes_count_as_links(pc):
    assert pc.linked_issue_numbers("Fixes #12, refs #34 and closes #56") == [12, 34, 56]
    assert pc.check("fix/34-ct-map", "Refs #34", issue(FULL, number=34)) == []


def test_branch_and_description_must_name_the_same_issue(pc):
    problems = pc.check("feat/300-money-sankey", "Closes #301", issue(FULL))
    assert any("#300" in p and "#301" in p for p in problems)


@pytest.mark.parametrize("missing", PARTS)
def test_an_issue_missing_a_part_fails_naming_it(pc, missing):
    body = "".join(f"## {p}\ntext\n" for p in PARTS if p != missing)
    problems = pc.check("feat/300-money-sankey", "Closes #300", issue(body))
    assert any(missing in p for p in problems)


def test_bold_labels_count_as_parts(pc):
    body = "**Problem:** x\n**Done when:** y\n**Contract:** z\n**Read first:** w\n"
    assert pc.missing_parts(body) == []


def test_issues_opened_before_the_rule_pass_without_the_parts(pc):
    assert pc.check("fix/71-ct-map", "Closes #71", issue("old text", created="2026-06-04T20:47:29Z", number=71)) == []


def test_tool_branches_pass(pc):
    assert pc.check("dependabot/npm_and_yarn/vite-5.4.2", "", None) == []
    assert pc.check("renovate/loguru", "", None) == []


def test_prs_opened_before_the_rule_are_not_checked(pc):
    assert pc.applies_to_pr("2026-11-08T02:29:35Z") is False
    assert pc.applies_to_pr("2026-11-14T00:00:01Z") is True


def test_the_workflow_runs_auto_review_then_conventions():
    wf = (ROOT / ".github" / "workflows" / "pr-conventions.yml").read_text(encoding="utf-8")
    assert "pr_conventions.py" in wf and "auto_pr_review.py" in wf
    assert "issues: read" in wf and "pull-requests: read" in wf
    # Auto-review commits pull_requests/pr-N-review.md onto the head branch (#648).
    assert "contents: write" in wf
    assert "needs: [auto-review]" in wf
    assert "[skip review]" in wf


def test_the_conventions_checkout_reads_a_fork_prs_branch_from_the_fork():
    """A fork PR's branch exists only in the fork; fetching it from upstream failed the job before the checker ran (#2640)."""
    import yaml

    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "pr-conventions.yml").read_text(encoding="utf-8"))
    job = wf["jobs"]["pr-conventions"]
    checkout = next(s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/checkout"))
    assert checkout["with"]["repository"] == "${{ github.event.pull_request.head.repo.full_name }}"
    assert checkout["with"]["ref"] == "${{ github.head_ref }}"
    # The gate still runs when auto-review is skipped, which it always is for a fork.
    assert job["if"] == "always()"
    assert "head.repo.full_name == github.repository" in wf["jobs"]["auto-review"]["if"]


def test_agents_md_states_the_rule_and_claude_md_imports_it():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    for part in PARTS:
        assert part in agents
    assert "<type>/<issue>-<slug>" in agents and "Closes #" in agents and "action-item" in agents
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "@AGENTS.md" in claude.split("\n## ")[0]          # imported before the first section
    docs = claude[claude.index("## Documentation Rules"):]
    root_rule = docs[: docs.index("\n## ")].split("- **Root:**", 1)[1].split("\n- ", 1)[0]
    assert "AGENTS.md" in root_rule and "CLAUDE.md" in root_rule   # allowed in the root


def test_the_issue_template_offers_the_four_parts():
    tpl = (ROOT / ".github" / "ISSUE_TEMPLATE" / "work-item.md").read_text(encoding="utf-8")
    for part in PARTS:
        assert f"## {part}" in tpl


def test_the_create_pr_and_pr_review_prompts_and_the_rubric_exist_and_agree():
    create = (ROOT / ".claude" / "commands" / "create-pr.md").read_text(encoding="utf-8")
    review = (ROOT / ".claude" / "commands" / "pr-review.md").read_text(encoding="utf-8")
    rubric = (ROOT / ".claude" / "review-rubric.md").read_text(encoding="utf-8")
    for text in (create, review):
        assert text.startswith("---\ndescription:")             # slash-command frontmatter
        assert "pull_requests/pr-<n>-review.md" in text and "review-rubric.md" in text
    assert "Closes #<issue>" in create and "<type>/<issue>-<slug>" in create
    for scan in ("Secrets", "Fabricated data", "Personal data", "Destructive"):
        assert scan in rubric
    for check in ("Frontend Build", "Documentation Build", "Backend Tests", "API Types"):
        assert check in rubric and check in create


def test_reviews_live_in_pull_requests_and_agents_md_says_so():
    assert (ROOT / "pull_requests" / "README.md").is_file()
    assert not (ROOT / "pull_request").exists()
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "/create-pr" in agents and "/pr-review" in agents and "pull_requests/pr-<n>-review.md" in agents


def run_main(pc, tmp_path, monkeypatch, pr, issue=None):
    """main() on a made-up pull_request event, with the issue lookup stubbed (no network)."""
    import json as _json
    ev = tmp_path / "event.json"
    ev.write_text(_json.dumps({"pull_request": pr}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(ev))
    monkeypatch.setattr(pc, "fetch_issue", lambda repo, number, token: issue)
    return pc.main()


def test_main_skips_tool_branches_even_when_the_body_quotes_upstream_fixes(pc, tmp_path, monkeypatch):
    pr = {"created_at": "2026-12-01T00:00:00Z", "head": {"ref": "dependabot/npm_and_yarn/vite-5"}, "body": "- Fixes #4521 upstream"}
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=None) == 0


def test_main_fails_with_an_annotation_when_the_linked_issue_cannot_be_read(pc, tmp_path, monkeypatch, capsys):
    pr = {"created_at": "2026-12-01T00:00:00Z", "head": {"ref": "fix/999-ghost"}, "body": "Closes #999"}
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=None) == 1
    assert "::error::" in capsys.readouterr().out


def test_main_passes_a_good_pr(pc, tmp_path, monkeypatch):
    # Before REVIEW_SINCE: no review file required.
    pr = {"created_at": "2026-11-20T00:00:00Z", "number": 300, "head": {"ref": "feat/300-money-sankey"}, "body": "Closes #300"}
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=issue(FULL)) == 0


def test_main_requires_review_file_from_review_since(pc, tmp_path, monkeypatch, capsys):
    pr = {
        "created_at": "2026-12-01T00:00:00Z",
        "number": 300,
        "head": {"ref": "feat/300-money-sankey"},
        "body": "Closes #300",
    }
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=issue(FULL)) == 1
    assert "pull_requests/pr-300-review.md" in capsys.readouterr().out


def test_main_passes_when_review_file_has_verdict(pc, tmp_path, monkeypatch):
    pr = {
        "created_at": "2026-12-01T00:00:00Z",
        "number": 300,
        "head": {"ref": "feat/300-money-sankey"},
        "body": "Closes #300",
    }
    review = tmp_path / "pull_requests" / "pr-300-review.md"
    review.parent.mkdir(parents=True)
    review.write_text("---\nverdict: approve\n---\n# ok\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=issue(FULL)) == 0


def test_review_file_problems_helper(pc, tmp_path):
    assert any("missing" in p for p in pc.review_file_problems(tmp_path, 1))
    path = tmp_path / "pull_requests" / "pr-1-review.md"
    path.parent.mkdir(parents=True)
    path.write_text("# no verdict\n", encoding="utf-8")
    assert any("verdict" in p for p in pc.review_file_problems(tmp_path, 1))
    path.write_text("verdict: approve\n", encoding="utf-8")
    assert pc.review_file_problems(tmp_path, 1) == []


def test_the_colon_form_counts_as_a_link(pc):
    assert pc.linked_issue_numbers("Closes: #7, Resolves: #8") == [7, 8]


def test_an_unfilled_template_lacks_all_four_parts(pc):
    tpl = (ROOT / ".github" / "ISSUE_TEMPLATE" / "work-item.md").read_text(encoding="utf-8").split("---", 2)[2]
    assert pc.missing_parts(tpl) == list(PARTS)


def test_headings_inside_comments_or_with_no_text_do_not_count(pc):
    body = "<!--\n## Problem\nx\n-->\n## Done when\n\n## Contract\n- z\n## Read first\n- w\n"
    assert pc.missing_parts(body) == ["Problem", "Done when"]


def test_bold_phrase_inside_a_bullet_is_not_a_section_label(pc):
    # #523: "- **Plain summary.** ..." under "## Done when" must not end the section.
    body = (
        "## Problem\nA thing is wrong.\n\n"
        "## Done when\n- **Plain summary.** The page says it plainly.\n- **No charts.** Gone.\n\n"
        "## Contract\nNo new names.\n\n## Read first\n- a file\n"
    )
    assert pc.missing_parts(body) == []


def test_bold_label_at_line_start_still_counts(pc):
    body = "**Problem:** wrong.\n**Done when:** fixed.\n**Contract:** none.\n**Read first:** a file.\n"
    assert pc.missing_parts(body) == []


def test_bold_lead_in_under_contract_does_not_end_the_section(pc):
    # #4605 / #4647: bold text like "**dbt `place_transcribed_meeting`**" directly under "## Contract".
    body = (
        "## Problem\nMeetings we hold never reach a place's list.\n\n"
        "## Done when\n- Served by a new model.\n\n"
        "## Contract\n\n"
        "**dbt `place_transcribed_meeting`** (gold, published to `public`). Grain: one row per `video_id`.\n\n"
        "**dbt `place_platform_meeting`** (gold, published to `public`). Grain: one row per platform meeting.\n\n"
        "## Read first\n- `api/routes/meeting_browse.py`\n"
    )
    assert pc.missing_parts(body) == []


def test_bold_lead_in_with_part_prefix_is_not_a_section_boundary(pc):
    body = (
        "## Problem\n**Problem details:** something broke.\n\n"
        "## Done when\n- Fixed.\n\n"
        "## Contract\n**Contract additions:** new column.\n\n"
        "## Read first\n- a file\n"
    )
    assert pc.missing_parts(body) == []


def test_bold_label_matching_part_still_acts_as_section_boundary(pc):
    # Case-insensitive with optional trailing colon.
    body = "**problem:** wrong.\n**Done when**\n- fixed.\n**CONTRACT:** none.\n**read first :** a file.\n"
    assert pc.missing_parts(body) == []
    # An empty ## Contract immediately followed by a bold **Read first:** label still fails.
    empty_contract = (
        "## Problem\nwrong.\n\n"
        "## Done when\n- fixed.\n\n"
        "## Contract\n\n"
        "**Read first:** a file.\n"
    )
    assert pc.missing_parts(empty_contract) == ["Contract"]


def test_genuinely_empty_contract_and_comment_only_contract_still_fail(pc):
    empty = "## Problem\nx\n## Done when\n- y\n## Contract\n\n## Read first\n- w\n"
    assert pc.missing_parts(empty) == ["Contract"]
    commented = (
        "## Problem\nx\n## Done when\n- y\n"
        "## Contract\n<!-- Describe API or table contract -->\n"
        "## Read first\n- w\n"
    )
    assert pc.missing_parts(commented) == ["Contract"]
    trailing_empty = "## Problem\nx\n## Done when\n- y\n## Read first\n- w\n## Contract\n   \n"
    assert pc.missing_parts(trailing_empty) == ["Contract"]


FORK_PR = {
    "created_at": "2026-12-01T00:00:00Z",
    "number": 300,
    "head": {"ref": "feat/300-money-sankey", "repo": {"full_name": "contributor/open-navigator"}},
    "base": {"repo": {"full_name": "getcommunityone/open-navigator"}},
    "body": "Closes #300",
}


def test_main_passes_a_fork_pr_with_branch_issue_and_review_file(pc, tmp_path, monkeypatch):
    # The fork's checkout carries the review file the contributor committed (#2640).
    review = tmp_path / "pull_requests" / "pr-300-review.md"
    review.parent.mkdir(parents=True)
    review.write_text("---\nverdict: approve-with-nits\n---\n# ok\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert run_main(pc, tmp_path, monkeypatch, FORK_PR, issue=issue(FULL)) == 0


def test_main_fails_a_fork_pr_without_a_review_file_and_says_so(pc, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert run_main(pc, tmp_path, monkeypatch, FORK_PR, issue=issue(FULL)) == 1
    out = capsys.readouterr().out
    assert "pull_requests/pr-300-review.md" in out


def test_main_fails_a_fork_pr_whose_branch_names_no_issue(pc, tmp_path, monkeypatch, capsys):
    pr = {**FORK_PR, "head": {**FORK_PR["head"], "ref": "main"}}
    monkeypatch.setenv("GITHUB_WORKSPACE", str(tmp_path))
    assert run_main(pc, tmp_path, monkeypatch, pr, issue=issue(FULL)) == 1
    assert "<type>/<issue>-<slug>" in capsys.readouterr().out
