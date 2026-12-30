---
pr: 5696
branch: feat/5464-scheduled-warehouse-backup
title: "feat(backup): the warehouse copies itself to Google Drive every night in the quiet hours (#5464)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 521351972594a5b4e0b045c81d71f9f38f42c965
verdict: request-changes
---

# PR Review: feat(backup): the warehouse copies itself to Google Drive every night in the quiet hours (#5464)

## Summary

Automated review (#648) for PR #5696 on `feat/5464-scheduled-warehouse-backup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/backup/full_pieces.py`
- `packages/hosting/systemd/warehouse-backup.service`
- `packages/hosting/systemd/warehouse-backup.timer`
- `packages/hosting/tests/test_full_pieces_backup_5464.py`
- `pull_requests/pr-5696-review.md`
- `web_docs/docs/deployment/backups.md`
- `web_docs/docs/development/data-size-and-storage.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `521351972594`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
