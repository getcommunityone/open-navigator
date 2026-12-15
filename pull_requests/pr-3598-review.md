---
pr: 3598
branch: fix/3597-release-freeze-rc-patch
title: "fix(release): freeze and pre-launch rc fixes get commands; footer rc links stop 404ing"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code), after the github-actions auto-review
verdict: approve-with-nits
---

# PR Review: fix(release): freeze and pre-launch rc fixes get commands; footer rc links stop 404ing

## Summary
Before this PR, the release process from #3596 had no tool path for the v1.0.0 freeze or for the launch-blocker fixes after it. `hosting.release` now does the whole launch path:
- `freeze` tags a green main commit as `vX.Y.0-rc.N` and cuts `release/vX.Y` from it in one atomic push.
- `patch` carries main-first fixes onto the release branch as the next rc.
- `tag --ref origin/release/vX.Y` tags the branch without a checkout, and refuses a tag that sits on the wrong branch.

It also fixes the three nits: the publish temp file is deleted, the footer's rc link no longer 404s, and `Dockerfile.app` now bakes `APP_VERSION`. The page's commands now match the CLI exactly, and the PR adds a freeze-day sequence. The new tests run the full path against a throwaway repo with a local bare origin. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 8 (+~420 / -127)
- Areas touched: packages (hosting) / web_app / web_docs / Dockerfile.app
- Commits: f35cb3068 fix(release): freeze and pre-launch rc fixes get commands; footer rc links stop 404ing; e85522b82 auto-review; this review
- Range reviewed: `f6f968beb..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge |
| Backend Tests | read before merge |
| API Types | read before merge |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No tokens anywhere. The tests use an isolated `GIT_CONFIG_GLOBAL` with a `release-test@example.invalid` identity.
- Fabricated data: clean. The footer still shows only a real `vX.Y.Z[-rc.N]` value. An rc links to the docs page, and nothing is invented.
- Personal data: clean.
- Destructive data changes: none. Nothing in the tool deletes a branch or a remote tag. The only `git tag -d` removes the local tag after a failed atomic push, so a rerun isn't blocked by a tag that never reached origin.

## Strengths
- Tests run the real launch path: freeze, a refused rc on main, patch rc.4 (dry run, then applied), a rebase-merge stand-in, the rc.4 tag, the `v1.0.0` tag, a refused rc.5 and a post-launch `v1.0.1` patch. They use a real git repo with a local bare `origin`, with no network and no pushes elsewhere, so every guard runs against real git behaviour rather than canned strings.
- `freeze` pushes the tag and the branch in one `git push --atomic`, so a half-done freeze (tag pushed, branch missing) can't happen.
- The branch rule is one small pure function, `tag_branch`, and `tag` enforces it. An rc tagged on main after the freeze is refused, and so is a final tagged off the release branch.
- `patch` refuses a PR that is already on the release branch (for example, one merged before the freeze), so it doesn't fail later with a confusing empty cherry-pick.
- The page's commands were checked against each `--help`, and every concrete command line on the page was parsed by the CLI.
- Dry runs against the real repository wrote nothing: `freeze v1.0.0-rc.3` would tag f6f968b, and `patch v1.0.0-rc.4` refused because there's no freeze yet.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/hosting/src/hosting/release.py`, `cmd_patch`: a fix that was already cherry-picked in an earlier patch PR has a new sha, so the "already on release/vX.Y" ancestry check misses it. The cherry-pick then comes out empty and is reported as a conflict. `git cherry` could detect it. This is rare (it means passing the same PR to two patch runs), and the message still names the worktree to inspect.
- The page's tracker_sync lines cite `releases` and `release --released --github-url` from agile-navigator #33. They were checked with `--help` on that branch. If #33 changes its flags before it merges, this page needs the same edit.
- `release.py` keeps its ~120-column style. `ruff format` would reflow the whole file (it already did before this PR), and CI doesn't enforce format.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3597 has all four parts, `Story: OPS-2.2`, Jira SCRUM-2372; branch `fix/3597-release-freeze-rc-patch`; `Closes #3597` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | `python -m hosting.release freeze`; nothing in `scripts/` |
| dbt for transformations | N/A | |
| Naming / Keys / Calendar years | N/A | |
| Scope label / match evidence | N/A | |
| Docs | Yes | `web_docs/docs/development/release-process.md` updated in the same PR |
| Telemetry and logging | Yes | loguru |
| Tests | Yes | Each new guard and command path has a test that fails without the change; the old fake-git `cmd_tag` tests moved to the real-repo file |
| Shared libraries | Yes | `packages/hosting/tests` 106 passed; nothing else imports `hosting.release` |

## Test Coverage
- Ran locally: `packages/hosting/tests` (106 passed), `ruff check` on the changed Python, `web_app` vitest `releaseVersion.test.ts` (12 passed) and `npx tsc --noEmit` (clean).
- Not run: a real Docker build of `Dockerfile.app`. The change adds ARG and ENV lines only, in the same pattern as `Dockerfile.huggingface`. CI's Docker Build Test builds `Dockerfile.huggingface` only.

## Verdict
approve-with-nits. Merge once the required checks are green.
