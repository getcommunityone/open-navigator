---
pr: 4466
branch: cursor/fix-4377-backup-drive-link-c8ad
title: "fix(backups): bind-mount Drive into open-navigator-backups (#4377)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator (cursor cloud overnight)
verdict: approve
---

# PR Review: fix(backups): bind-mount Drive into open-navigator-backups (#4377)

## Summary
Fixes the nested-symlink bug: `ln -sfn` onto the tracked `open-navigator-backups/`
directory created a link inside it, so setup looked ready while dumps stayed local.
Setup now bind-mounts `My Drive/CommunityOne/open-navigator-backups`, and
`backup-preflight` fails on a plain local directory. Offline tests cover the nesting
bug and preflight rules. Verdict: approve.

## Scope of Change
- Files changed: 5 (+284 / -36) plus this review; plus cherry-picked conventions commit
- Areas touched: Makefile, packages/hosting, web_docs, open-navigator-backups README
- Commits: conventions cherry-pick; `654d3354e` fix(backups): bind-mount…
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; subscribed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- Personal data / privacy: clean. Docs warn not to share CommunityOne (private backups).
- Destructive data: clean. No warehouse deletes; only removes mistaken nested symlinks under the backups dir during setup.
- Nonprofit / neutral: N/A.

## Strengths
- Reproduces the `ln -sfn` nesting failure in a tmp-dir test before asserting the fix plan.
- Keeps the tracked directory for #612; bind-mount matches the README advice.
- Preflight no longer treats a local directory as "ready".

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Makefile and #4378 both name CommunityOne; if that PR merges first, expect a small Makefile conflict on `setup-backup-drive` (this PR is the one that fixes nesting).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4377; branch `cursor/fix-4377-…-c8ad` |
| Conventional Commits | yes | |
| New Python in packages/ | yes | `hosting.backup.drive_link` |
| Docs under web_docs | yes | quickstart updated |
| Tests | yes | 7 offline tests |

## Test Coverage
- `pytest packages/hosting/tests/test_backup_drive_link_4377.py` → 7 passed
- `make backup-preflight` → fails on local dir as intended
- Not run: live Drive bind-mount

## Verdict
approve — merge when required CI is green (and after human APPROVE if that remains the overnight rule for this worker's PRs).
