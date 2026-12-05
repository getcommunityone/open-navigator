---
pr: 1921
branch: fix/833-auto-review-push-race
title: "fix(ci): handle concurrent review push in auto-review workflow"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(ci): handle concurrent review push in auto-review workflow

## Summary
PR #1921 updates the `Commit and push review file` step in `.github/workflows/pr-conventions.yml` so the `Write pull_requests/pr-N-review.md` job no longer fails with a non-fast-forward push rejection when the PR author pushes their own review (or another commit) while the job is running (#833). It moves `PR_NUMBER` into step `env:` (zero `${{ }}` expansions in the `run:` block), records `before_sha` prior to committing, fetches `origin "$GITHUB_HEAD_REF"` on push rejection, fails loudly (`exit 1`) if the remote branch did not move (non-race errors such as token/permission/branch-protection failures), and exits `0` cleanly when the branch moved (either because `pull_requests/pr-N-review.md` is already on the remote head or because a newer commit has its own `synchronize` run). Regression tests in `tests/test_auto_pr_review.py` cover all three cases against real bare git remotes, and `web_docs/docs/for-students.md` documents the behavior. All mandatory scans are clean and both non-blocking edge cases flagged during initial review were fixed and verified before approval.

## Scope of Change
- Files changed: 3 (+137 / -4, excluding this review file)
  - `.github/workflows/pr-conventions.yml`
  - `tests/test_auto_pr_review.py`
  - `web_docs/docs/for-students.md`
- Areas touched: ci / tests / web_docs
- Commits:
  - `88e93fe1` `fix(ci): handle concurrent review push in auto-review workflow`
  - `816ae567` `docs(pr-1921): auto-write rubric review [skip review]`
  - follow-up commit fixing both `Should fix` items and updating this review
- Range reviewed: `d85f638bc5afff104382365cc0ea9a7477f7fe14..HEAD`

## CI Status
| Check | Status |
|---|---|
| `PR conventions / Write pull_requests/pr-N-review.md` | Pass (verified on `88e93fe1`, re-running on updated head) |
| `PR conventions / PR conventions (linked issue)` | Pass |
| `CI - Build & Test / API Types` | Pass |
| `CI - Build & Test / Documentation Build` | Pass |
| `CI - Build & Test / Frontend Build` | Pass |
| `CI - Build & Test / Detect Changes` | Pass |
| `CI - Build & Test / Backend Tests` | Re-running on updated head (44/44 convention & auto-review tests pass locally) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** Clean. Only references `REVIEW_BOT_TOKEN` by name in docs; no credentials, tokens, passwords, `.env`, or cookies.
- **Fabricated data in served paths:** Clean. Neither `api/` nor `web_app/src/` is modified.
- **Personal data / Privacy & data ethics (`AGENTS.md`, #1080):** Clean. No user data, private persons, sensitive traits, minors, scraping, messaging, or CareQuest references.
- **Destructive or bulky data changes:** Clean. No `data/cache/` deletions, large raw files, or warehouse edits.
- **Shell-injection safety:** Clean. `PR_NUMBER` moved to `env:`; zero `${{ }}` expansions remain in `Commit and push review file`; all shell variables double-quoted; `test_no_run_block_expands_pr_fields_into_the_shell` passes.

## Strengths
- End-to-end integration tests execute the actual `run:` block parsed from `.github/workflows/pr-conventions.yml` against bare and cloned git repos in detached-HEAD mode (matching `actions/checkout@v4`).
- Distinguishes genuine branch-movement races (`remote_sha != before_sha`) from real push failures (`remote_sha == before_sha`), failing loudly on token/permission/branch-protection errors.
- Avoids rebasing a stale `C1` review onto a newer code commit `C2`, preventing a stale review from preempting `C2`'s own `synchronize` auto-review scan.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Both items raised by the initial read-only subagent review have been addressed in the follow-up commit:
1. **Non-race push failures silently exited `0` (`.github/workflows/pr-conventions.yml`) — RESOLVED:** Now compares `remote_sha=$(git rev-parse FETCH_HEAD)` against `before_sha=$(git rev-parse HEAD)` captured before committing; exits `1` with `::error::` if the remote branch did not move. Verified by `test_push_step_fails_loudly_when_push_rejected_without_branch_moving`.
2. **Rebasing a stale review onto a newer code commit could preempt the newer commit's own scan (`.github/workflows/pr-conventions.yml`) — RESOLVED:** Removed the rebase-and-retry path; when the branch moved to a newer commit without a review file, the stale job exits `0` and leaves review generation to the newer `synchronize` workflow run. Verified by `test_push_step_skips_stale_review_when_branch_moved_without_review`.

### 🔵 Nits / suggestions (Minor)
None remaining.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Issue #833 has all four sections (`Problem`, `Done when`, `Contract`, `Read first`); branch `fix/833-auto-review-push-race` and PR `Closes #833` match. |
| Conventional Commits | Pass | `fix(ci): ...` commits follow Conventional Commits. |
| No fabricated data | Pass | No served paths touched. |
| New Python in `packages/` | N/A | Only `tests/test_auto_pr_review.py` modified. |
| dbt for transformations | N/A | No dbt/SQL changes. |
| Naming / Keys / Calendar years | N/A | No data models or API schemas touched. |
| Scope label / Match evidence | N/A | No frontend changes. |
| Docs | Pass | Updated `web_docs/docs/for-students.md` in the same PR. |
| Telemetry and logging | N/A | No FastAPI or package runtime code changed. |
| Tests | Pass | Added 3 bare-git integration tests covering author review race, newer code commit race, and non-race push failure. |
| Shared libraries | N/A | No `packages/` changes. |

## Test Coverage
- Local `pytest tests/test_auto_pr_review.py tests/test_pr_conventions.py -v`: **44 passed** (including all 3 new `#833` tests and `test_no_run_block_expands_pr_fields_into_the_shell`).
- Local `ruff check tests/test_auto_pr_review.py`: **All checks passed**.

## Verdict
`approve` — clean, well-tested fix for #833 with both initial review findings resolved and verified. Ready to squash-merge once CI checks pass on the latest commit.
