---
pr: 5121
branch: fix/1775-backup-live-database
title: "fix(hosting): back up the live database's own tables daily, not the old database's"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: e992b8694eb60478bce2baace07d45a66ab5cc57
verdict: approve
---

# PR Review: fix(hosting): back up the live database's own tables daily, not the old database's

## Summary

Automated review (#648) for PR #5121 on `fix/1775-backup-live-database`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/backup/runtime_tables.py`
- `packages/hosting/systemd/runtime-backup.service`
- `packages/hosting/systemd/runtime-backup.timer`
- `packages/hosting/tests/test_runtime_tables_backup_1775.py`
- `packages/hosting/tests/test_runtime_tables_drive_1775.py`
- `web_docs/docs/deployment/backups.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `e992b8694eb6`.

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
