---
pr: 4713
branch: feat/4342-sync-changed-only
title: "feat(hosting): add --changed-only and --max-upload-mb to sync_public_to_neon (#4342)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 1ec1694e97263aaf063fe8554ef3b87b2b137752
verdict: request-changes
---

# PR Review: feat(hosting): add --changed-only and --max-upload-mb to sync_public_to_neon (#4342)

## Summary

Automated review (#648) for PR #4713 on `feat/4342-sync-changed-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_sync_changed_only_4342.py`
- `web_docs/docs/deployment/lakebase-production.md`

## CI Status

See the PR checks on `1ec1694e9726`.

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
