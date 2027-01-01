---
pr: 6018
branch: fix/6016-backup-space-check
title: "fix(backups): count the room the Linux disk file already has on C: (#6016)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: b674511c95d1213589120239ffe00c9a19b03480
verdict: approve
---

# PR Review: fix(backups): count the room the Linux disk file already has on C: (#6016)

## Summary

Automated review (#648) for PR #6018 on `fix/6016-backup-space-check`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/backup/full_pieces.py`
- `packages/hosting/tests/test_full_pieces_backup_5464.py`
- `web_docs/docs/deployment/backups.md`

## CI Status

See the PR checks on `b674511c95d1`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
