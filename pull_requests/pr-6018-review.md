---
pr: 6018
branch: fix/6016-backup-space-check
title: "fix(backups): count the room the Linux disk file already has on C: (#6016)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: b674511c95d1213589120239ffe00c9a19b03480
verdict: approve
---

# PR Review: fix(backups): count the room the Linux disk file already has on C: (#6016)

## Summary

The backup's space check counts half of the unused room inside the Linux disk file as free, and a running dump stops when a
disk falls under its floor. Reviewed by the agent that wrote it.

## Scope of Change

- `packages/hosting/src/hosting/backup/full_pieces.py`
- `packages/hosting/tests/test_full_pieces_backup_5464.py`
- `web_docs/docs/deployment/backups.md`

## CI Status

See the PR checks on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Personal data: none
- Destructive changes: a stopped dump removes only the local part files it has just written, as a failed dump already did.
  Nothing on Drive and nothing in the database is removed.

## Strengths

- Measured before it was changed: 4 GB written, 0 MB taken from C:.
- Falls back to the old rule when the disk file isn't found, or when there are two.
- The floors are the same, and are now also checked every 64 MB while a piece is written.
- 60 tests pass, with one for the stop during a dump.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The measurement was one 4 GB file. A 16 GB piece could still grow the disk file in part; the check while it is written is
  what protects C: then.

## Verdict

**approve**
