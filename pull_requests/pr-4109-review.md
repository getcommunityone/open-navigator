---
pr: 4109
branch: feat/1775-drive-upload
title: "feat(hosting): copy the private runtime-table backup to Google Drive"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 5c781519bcba5e1bf251a2ba791c9877530104cf
verdict: request-changes
---

# PR Review: feat(hosting): copy the private runtime-table backup to Google Drive

## Summary

Automated review (#648) for PR #4109 on `feat/1775-drive-upload`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/backup/runtime_tables.py`
- `packages/hosting/tests/test_runtime_tables_drive_1775.py`
- `web_docs/docs/deployment/backups.md`

## CI Status

See the PR checks on `5c781519bcba`.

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
