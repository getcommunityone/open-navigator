"""PR conventions (AGENTS.md, "Issues first"; issue #225): every pull request belongs to a logged issue.

Fails, naming each problem, when the branch is not <type>/<issue>-<slug>, when the description has no
"Closes #<n>" (or Fixes / Refs), when the branch and the description name different issues, or when the linked
issue, opened from PARTS_SINCE, lacks one of the four parts. Tool branches (dependabot/, renovate/) and pull requests
opened before PARTS_SINCE are not checked. Run by .github/workflows/pr-conventions.yml on each pull request; reads
the event file and, with the workflow's read-only token, the linked issue."""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

PARTS = ("Problem", "Done when", "Contract", "Read first")
PARTS_SINCE = "2026-11-14"
# Written PR reviews required from this date (#648); older open PRs keep the prior bar.
REVIEW_SINCE = "2026-11-22"
TYPES = "feat|fix|docs|chore|refactor|test|perf|ci|build|revert"
BRANCH = re.compile(rf"^(?:{TYPES})/(\d+)-[a-z0-9][a-z0-9-]{{0,39}}$")
# Cursor cloud agents must use cursor/<type>-<issue>-<slug>-c8ad (#4451).
CURSOR_CLOUD_BRANCH = re.compile(
    rf"^cursor/(?:{TYPES})-(\d+)-[a-z0-9][a-z0-9-]{{0,39}}-c8ad$"
)
TOOL_BRANCHES = ("dependabot/", "renovate/", "kaggle-results/")
LINK = re.compile(r"\b(?:closes|closed|close|fixes|fixed|fix|resolves|resolved|resolve|refs)\b\s*:?\s*#(\d+)\b",
                  re.IGNORECASE)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
FENCE = re.compile(r"^```.*?^```", re.DOTALL | re.MULTILINE)
VERDICT_RE = re.compile(
    r"^verdict:\s*(approve|approve-with-nits|request-changes)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
PARTS_LOWER = {p.casefold() for p in PARTS}
SECTION_HEAD = re.compile(
    r"^\s*#+\s*([A-Za-z][^\n]*?)\s*$"
    r"|^[ \t]*\*\*\s*([A-Za-z][^*\n]*?)\s*:?\s*\*\*",
    re.MULTILINE,
)


def linked_issue_numbers(body: str) -> list[int]:
    """The issues a PR description links, in order: Closes / Fixes / Resolves / Refs #<n>."""
    return [int(n) for n in LINK.findall(body or "")]


def missing_parts(issue_body: str) -> list[str]:
    """The four parts an issue body lacks. A part counts when it is a heading (## Problem) or a bold label
    (**Problem:**) matching one of PARTS with some text under it, outside HTML comments and code fences, so a
    template left unfilled (its guidance sits in comments) lacks all four. Arbitrary bold lead-in lines such as
    ``**dbt `foo`**`` under a section heading do not end the section (#4647)."""
    text = FENCE.sub("", COMMENT.sub("", issue_body or ""))
    starts = []
    for m in SECTION_HEAD.finditer(text):
        heading, bold = m.group(1), m.group(2)
        if bold is not None and bold.strip().rstrip(":").strip().casefold() not in PARTS_LOWER:
            continue
        starts.append((m.start(), m.end(), heading if heading is not None else bold))
    out = []
    for part in PARTS:
        found = False
        for i, (a, b, label) in enumerate(starts):
            if re.match(rf"{re.escape(part)}\b", label.strip().rstrip(":"), re.IGNORECASE):
                end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
                if text[b:end].strip(" \t\r\n:-"):
                    found = True
                    break
        if not found:
            out.append(part)
    return out


def applies_to_pr(created_at: str) -> bool:
    """Only pull requests opened from PARTS_SINCE are checked; older ones keep the rules they were opened under."""
    return (created_at or "")[:10] >= PARTS_SINCE


def review_required(created_at: str) -> bool:
    """PRs opened from REVIEW_SINCE must ship ``pull_requests/pr-<n>-review.md`` (#648)."""
    return (created_at or "")[:10] >= REVIEW_SINCE


def review_file_problems(repo_root: Path | str, pr_number: int) -> list[str]:
    """Missing review file or missing ``verdict:`` frontmatter line."""
    root = Path(repo_root)
    path = root / "pull_requests" / f"pr-{pr_number}-review.md"
    rel = f"pull_requests/pr-{pr_number}-review.md"
    if not path.is_file():
        return [
            f"missing {rel}: every PR needs a written review (AGENTS.md; #648). "
            "Run /pr-review, or wait for the PR conventions auto-review job to write one."
        ]
    text = path.read_text(encoding="utf-8")
    if not VERDICT_RE.search(text):
        return [
            f"{rel} has no 'verdict: approve|approve-with-nits|request-changes' line "
            "(YAML frontmatter; #648)"
        ]
    return []


def branch_issue_match(branch: str) -> re.Match[str] | None:
    """Match a local ``<type>/<issue>-<slug>`` branch or a Cursor cloud ``cursor/<type>-<issue>-<slug>-c8ad`` branch."""
    return BRANCH.match(branch) or CURSOR_CLOUD_BRANCH.match(branch)


def check(branch: str, body: str, issue: dict | None = None) -> list[str]:
    """The problems with one pull request; an empty list means it passes."""
    if branch.startswith(TOOL_BRANCHES):
        return []
    problems = []
    m = branch_issue_match(branch)
    if not m:
        problems.append(f"branch '{branch}' is not <type>/<issue>-<slug> (e.g. fix/71-ct-county-map) or "
                        "cursor/<type>-<issue>-<slug>-c8ad (Cursor cloud agents; #4451): open or find the "
                        "issue first and put its number in the branch name (AGENTS.md, 'Branches and pull requests')")
    links = linked_issue_numbers(body)
    if not links:
        problems.append("the PR description has no 'Closes #<issue>' (or 'Refs #<issue>' for one part of a larger issue)")
    if m and links and int(m.group(1)) not in links:
        problems.append(f"the branch names issue #{m.group(1)} but the description links "
                        + ", ".join(f"#{n}" for n in links))
    if issue is not None and (issue.get("created_at") or "")[:10] >= PARTS_SINCE:
        miss = missing_parts(issue.get("body") or "")
        if miss:
            problems.append(f"issue #{issue.get('number')} lacks: {', '.join(miss)} - add them as headings before the "
                            "first commit (AGENTS.md, 'What an issue says')")
    return problems


def fetch_issue(repo: str, number: int, token: str) -> dict | None:
    """The issue, or None (with an annotation saying why) when it can't be read."""
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/issues/{number}",
                                 headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}"})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print(f"::error::issue #{number} doesn't exist in {repo}: open it first (AGENTS.md, 'Issues first')")
                return None
            err = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001 - a network blip is retried once, then reported
            err = f"{type(e).__name__}: {e}"
    print(f"::error::issue #{number} could not be read ({err}); re-run the check")
    return None


def main() -> int:
    event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
    pr = event.get("pull_request") or {}
    if not applies_to_pr(pr.get("created_at", "")):
        print(f"PR opened {pr.get('created_at', '?')[:10]}, before {PARTS_SINCE}: not checked.")
        return 0
    branch, body = (pr.get("head") or {}).get("ref", ""), pr.get("body") or ""
    if branch.startswith(TOOL_BRANCHES):   # their bodies quote upstream changelogs ("Fixes #4521"): never looked up
        print(f"{branch}: a tool branch, not checked.")
        return 0
    m, links = branch_issue_match(branch), linked_issue_numbers(body)
    number = int(m.group(1)) if m else (links[0] if links else None)
    issue = fetch_issue(os.environ.get("GITHUB_REPOSITORY", ""), number, os.environ.get("GITHUB_TOKEN", "")) if number else None
    if number and issue is None:
        print(f"::error::the linked issue #{number} could not be checked, so the PR conventions check fails")
        return 1
    problems = check(branch, body, issue)
    # Written review file (#648): keyed by GitHub PR number, not the issue number.
    pr_number = pr.get("number")
    repo_root = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd())
    if (
        pr_number
        and review_required(pr.get("created_at", ""))
        and not branch.startswith(TOOL_BRANCHES)
    ):
        problems.extend(review_file_problems(repo_root, int(pr_number)))
    for p in problems:
        print(f"::error::{p}")
    print("PR conventions: OK" if not problems else f"PR conventions: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
