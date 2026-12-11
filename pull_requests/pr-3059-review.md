---
pr: 3059
branch: ci/2640-pr-conventions-fork-checkout
title: "ci(pr-conventions): check out a fork PR's branch from the fork"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent reviewer agent)
head_sha: 18e052154ec259e19924969078703c84c0edbd5a
verdict: approve
---

# PR Review: ci(pr-conventions): check out a fork PR's branch from the fork

## Summary
The `PR conventions (linked issue)` job checked out `github.head_ref` from the upstream repository, so every fork PR
failed at checkout before the checker ran (#2590). This PR adds
`repository: ${{ github.event.pull_request.head.repo.full_name }}` to that job's checkout and keeps
`ref: ${{ github.head_ref }}`. A same-repo PR resolves to this repository, so it behaves as before. A fork PR is
fetched from the fork. `pr_conventions.py` is not changed, as the issue's Contract requires. The issue lookup still uses
`GITHUB_REPOSITORY` (upstream), which is correct. A new test parses the workflow and pins the checkout, and the docs
page now says how fork PRs are handled. I found nothing blocking. Verdict: approve.

## Scope of Change
- Files changed: 3 (+52 / -0, not counting this review file)
- Areas touched: ci, tests, web_docs
- Commits:
  - 18e052154 ci(pr-conventions): check out a fork PR's branch from the fork
  - 6cdd5e857 docs(pr-3059): auto-write rubric review [skip review] (CI bot, replaced by this file)
- Range reviewed: `origin/main...18e052154` (the code change), plus the bot's review commit

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | success on 18e052154 (this run already used the new checkout on a same-repo PR) |
| Write pull_requests/pr-N-review.md | success on 18e052154 |
| Frontend Build | success on 18e052154 |
| Documentation Build | success on 18e052154 |
| Backend Tests | in progress on 18e052154 at review time |
| API Types | in progress on 18e052154 at review time |
| CodeQL (actions, python, js-ts) | success on 18e052154 |

The checks on 6cdd5e857 (the bot's review commit) were still queued when this review was written. Required checks must
be green on the latest head before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The workflow refers only to `secrets.GITHUB_TOKEN`. The test fixtures use made-up repo names
  (`contributor/open-navigator`).
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/src/` changed.
- Personal data / privacy: clean.
- Destructive or bulky data changes: clean.

## Strengths
- The fix is the smallest one that works: one `with:` key. It keeps the existing "fetch the branch tip after the
  auto-review push" behaviour that the earlier `ref: github.head_ref` choice was there for.
- The security reasoning holds. The trigger is `pull_request`, not `pull_request_target`, so a fork's run already
  uses the fork's own workflow file (from the merge commit), gets no secrets and gets a read-only `GITHUB_TOKEN`.
  Running the fork's copy of `pr_conventions.py` gives the fork no control it didn't already have.
- The repository is public, so a read-only `GITHUB_TOKEN` can clone a public fork.
- The workflow test also pins the two things fork PRs rely on: `pr-conventions` runs with `if: always()`, and
  `auto-review` is limited to same-repo heads.
- The docs line in `dataops-walkthrough.md` tells fork contributors that they have to commit the review file
  themselves.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `tests/test_pr_conventions.py:242-261`: the three fork-shaped `main()` tests would also pass on `main`, because
  `pr_conventions.py` never reads `head.repo`. They do cover Done-when line 2 at the script level (pass with a good
  branch, issue and review file; fail for a missing review file or a branch with no issue). Only
  `test_the_conventions_checkout_reads_a_fork_prs_branch_from_the_fork` would have caught the original bug. I checked
  this by reading `main()` (lines 130-158). No change needed. This is a note on what the tests prove.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `ci/2640-...`; body says `Closes #2640`; #2640 has Problem, Done when, Contract and Read first |
| Conventional Commits | Yes | `ci(pr-conventions): ...` with the co-author trailer |
| No fabricated data | Yes | Nothing in a served path |
| New Python in `packages/` | N/A | Nothing added to `scripts/` |
| dbt for transformations | N/A | |
| Naming | N/A | |
| Keys | N/A | |
| Calendar years | N/A | |
| Scope label matches filter | N/A | |
| Match evidence on filtered tiles | N/A | |
| Docs | Yes | The governed page `web_docs/docs/development/dataops-walkthrough.md` is updated in the same PR |
| Telemetry and logging | N/A | |
| Tests | Yes | The workflow-parse test fails without the change |
| Shared libraries | N/A | No `packages/` change |

Done when:
- "The workflow checks out a fork PR's head (`head.sha` with `head.repo.full_name`, or the merge ref) and the check
  runs on fork PRs": met in substance. It uses `head_ref` (the branch name) instead of `head.sha`, which the issue
  allows as an equivalent, and it keeps the post-auto-review tip behaviour. A real fork run can only happen after
  merge, and the PR body says so. The same-repo path is already shown working by the green `PR conventions` run on
  18e052154.
- "A fork PR with a good branch, issue and review file passes; one without fails for the right reason": covered by the
  three `main()` tests at the script level.

## Test Coverage
I ran these locally in `/home/developer/projects/on-2640`:
- `/home/developer/projects/open-navigator/.venv/bin/python -m pytest tests/test_pr_conventions.py tests/test_auto_pr_review.py -q`:
  48 passed
- `ruff check tests/test_pr_conventions.py`: all checks passed
- PyYAML, which the new test imports, is in `requirements.txt` and is already imported by other tests in CI.

Not run: a real fork PR, which can't run until the workflow is on `main`. No database or dbt was needed.

## Verdict
**approve.** Before merge, the required checks (Backend Tests, API Types, Frontend Build, Documentation Build) must be
green on the latest head commit.
