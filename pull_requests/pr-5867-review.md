---
pr: 5867
branch: fix/5866-backup-c-drive-floor
title: "fix(backups): give the C: drive its own floor, so the large tables are copied (#5866)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 71f96221e6115730a382290069a659b790fd843b
verdict: approve
---

# PR Review: fix(backups): give the C: drive its own floor, so the large tables are copied (#5866)

## Summary

Automated review (#648) for PR #5867 on `fix/5866-backup-c-drive-floor`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/backup/full_pieces.py`
- `packages/hosting/tests/test_full_pieces_backup_5464.py`
- `web_docs/docs/deployment/backups.md`

## CI Status

See the PR checks on `71f96221e611`.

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
