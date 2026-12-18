---
pr: 4461
branch: cursor/fix-4377-backup-drive-symlink-c8ad
title: "fix(backups): bind-mount Drive over open-navigator-backups so dumps leave the machine"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cursor cloud agent (same session that wrote the change)
verdict: approve
---

# PR Review: bind-mount Drive over open-navigator-backups

## Summary

Fixes #4377: `make setup-backup-drive` no longer uses `ln -sfn` into the tracked
`open-navigator-backups/` directory (which nested the link and left dumps local). It
bind-mounts the Drive folder instead, and `backup-preflight` refuses a plain local
directory. Local tests for the failure mode and preflight pass. Verdict: approve.

## Scope of Change

- Files changed: 5 (+review) — `Makefile`, `open-navigator-backups/README.md`,
  `web_docs/docs/quickstart.md`, `tests/test_backup_drive_setup_4377.py`, conventions
  cherry-pick, this review
- Areas touched: Makefile / docs / tests / ci conventions
- Commits: `10c386801` chore(ci) cursor branch conventions; `bdc7cb4cc` fix(backups) bind-mount
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time |
| PR conventions | should pass (`cursor/fix-4377-…-c8ad` + `Closes #4377` + this file) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean
- **Fabricated data:** clean
- **Personal data:** clean — preflight exists to keep warehouse dumps off a non-Drive path
- **Destructive / bulky data:** clean — no cache deletes; mount/umount of the backup dir only

## Strengths

- Matches the README's bind-mount guidance and preserves #612 (local dir when unmounted).
- Preflight no longer treats `test -d` alone as proof dumps leave the machine.
- Tests pin the nested-`ln -sfn` failure and the new preflight accept/reject rules.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- PR #4378 will move the Drive path under `CommunityOne/`; it should keep bind-mount +
  preflight when it lands (called out in the PR body).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Closes #4377`; four parts present; `cursor/…-c8ad` |
| Conventional Commits | yes | |
| Docs with the change | yes | quickstart + README |
| Tests for behaviour | yes | 3 new tests |

## Test Coverage

- `pytest tests/test_backup_drive_setup_4377.py` → 3 passed
- Not run here: a real `make setup-backup-drive` against Google Drive for Desktop (needs WSL + Drive)

## Verdict

**approve.** Ready for human approval once required CI is green.
