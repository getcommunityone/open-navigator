---
pr: 4517
branch: perf/4513-redact-reuse-secret-list
title: "perf(core-lib): reuse the secret list while the environment is unchanged, so the Run buttons show"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 4b26c233639d06e9f8f74cc23d870364319fe900
verdict: approve
---

# PR Review: perf(core-lib): reuse the secret list while the environment is unchanged, so the Run buttons show

## Summary

Automated review (#648) for PR #4517 on `perf/4513-redact-reuse-secret-list`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/redact.py`
- `packages/core-lib/tests/test_redact.py`
- `web_app/src/api/batchJobs.ts`
- `web_docs/docs/development/log-redaction.md`

## CI Status

See the PR checks on `4b26c233639d`.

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
