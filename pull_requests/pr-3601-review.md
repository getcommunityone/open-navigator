---
pr: 3601
branch: fix/3600-release-cherry-pick-aware
title: "fix(release): notes and patch see cherry-picks; release-process page fixes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Claude Code), after the github-actions auto-review
verdict: approve-with-nits
---

# PR Review: fix(release): notes and patch see cherry-picks; release-process page fixes

## Summary
Fixes the five defects in #3600. `notes` (and `status`, `publish`) now leave out commits whose change already shipped
in the previous release as a cherry-pick, matched by patch-id (`git log --cherry-pick --right-only <prev>...<to>`) or
by the `-x` trailer. `patch` recognises a PR already carried to the release branch as a pick (ancestry, trailer or
`git cherry` patch-id), skips it with a warning, refuses when none remain, and always removes its temp worktree and
local branch. The release-process page has its dates table whole again, the exclusive `--since`, ADM/AN/SOC, and the
real tracker_sync command. Each regression test was run against main first and failed there. Verdict:
approve-with-nits.

## Scope of Change
- Files changed: 3 (+~190 / -25)
- Areas touched: packages (hosting) / web_docs
- Commits: 801a932e1 fix(release): notes and patch see cherry-picks; release-process page fixes; 1ab6a5fab auto-review; this review
- Range reviewed: `f7520f216..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge |
| Backend Tests | read before merge |
| API Types | read before merge |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Tests use an isolated `GIT_CONFIG_GLOBAL` with an `example.invalid` identity.
- Fabricated data: clean; no served path touched.
- Personal data: clean.
- Destructive data changes: none. The only deletions are the command's own temp worktree (`git worktree remove
  --force` on a `tempfile.mkdtemp` path) and its own local `chore/<issue>-release-...` branch, which on success lives
  on origin. No remote branch or tag is deleted.

## Strengths
- The notes fix covers both cases: an identical pick (patch-id) and a pick whose conflict resolution changed the patch
  (trailer); a separate test proves the second.
- The end-to-end fixture `_ship_v1_0_1` runs the real launch path (freeze, rc.4 patch, v1.0.0, v1.0.1 patch) on a
  throwaway repo with a local bare origin, so the regressions are checked against real git, not canned output.
- `patch` cleanup is in a `finally`, so a conflict, a failed push or a failed `gh pr create` all leave no worktree or
  local branch behind; the conflict message no longer points at a directory that is about to be removed.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/hosting/src/hosting/release.py` `already_picked`: the `git cherry ref sha sha^` patch-id check assumes a
  single-parent commit. True for squash merges (the repo's only merge mode into main); a merge commit would compare
  only part of its change. Verified by reading `git cherry` semantics; not reachable today.
- A dry run still can't predict a conflict (it would need a trial pick). Pre-existing; the applied run now fails
  cleanly.
- `release.py` is not `ruff format`-clean, as it wasn't on main; the repo has no ruff format config, and `ruff check`
  passes.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/3600-...`, `Closes #3600`; issue has the four parts and `Story: OPS-2.2`, Jira SCRUM-2375 attached |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | nothing in `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Docs | Yes | governed page `web_docs/docs/development/release-process.md` updated in the same PR |
| Telemetry and logging | Yes | loguru `logger.warning` for the skip |
| Tests | Yes | five regression tests, each failed on main before the fix |
| Shared libraries | Yes | `pytest packages/hosting/tests/` (111 passed); release.py has no importers outside its tests |

## Test Coverage
New: notes after v1.0.1 leave out the rc.4 and v1.0.1 fixes; trailer match when the patch changed; patch skips picked
PRs and picks the rest; patch refuses when all are picked; patch cleans up after a conflict. Run locally:
`pytest packages/hosting/tests/` 111 passed; `ruff check` clean on both changed Python files. Nothing touched the real
origin, GitHub Releases or Jira.

## Verdict
approve-with-nits. Merge once the required checks are green.
