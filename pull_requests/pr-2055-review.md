---
pr: 2055
branch: test/1659-discover-misses-ci-db
title: "test(batch-jobs): run discover-misses total-equals-badge and status checks in CI on disposable Postgres"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 95f7c7a0fd82c26748239a8bcf3f86f6e91ddc35
verdict: request-changes
---

# PR Review: test(batch-jobs): run discover-misses total-equals-badge and status checks in CI on disposable Postgres

## Summary

Automated review (#648) for PR #2055 on `test/1659-discover-misses-ci-db`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/db/test_discover_misses_db_1659.py`
- `tests/test_discover_misses_1592.py`
- `tests/test_failure_grid_800.py`

## CI Status

See the PR checks on `95f7c7a0fd82`.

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
