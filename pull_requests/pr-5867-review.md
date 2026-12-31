---
pr: 5867
issue: 5866
branch: fix/5866-backup-c-drive-floor
title: "fix(backups): give the C: drive its own floor, so the large tables are copied"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: af892a454f90ad900ad32a23405e9e453bb4ce41
verdict: approve-with-nits
---

# PR 5867: the C: drive gets its own floor in the nightly backup

## Summary
On 31 December the backup left out four large tables because 20 GB had to stay free on C:, which had 21 GB. C: now keeps 12 GB and the Linux disk still keeps 20 GB, so those tables fit.

## Scope of Change
- `full_pieces.py`: `WINDOWS_MIN_FREE`, and `enough_room` checks each disk against its own floor.
- Tests for both floors, with and without a Windows disk.
- One paragraph in the backups page.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits
- C: is still 98% full. This buys room for one piece at a time, and doesn't free any. A smaller C: would leave tables out again, and the job's alert names them.

## Rules checked
- Deletes nothing on Drive, on disk or in the warehouse.
- No secrets, no personal data.
- Docs changed in the same PR.
- Tests cover the night that failed (21 GB free, a 6 GB piece).
