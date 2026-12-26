---
pr: 5417
branch: fix/5416-core-lib-db-and-cache
title: "fix(core-lib): resolve OPEN_NAVIGATOR_DATABASE_URL, close bronze conns, and prevent cache poisoning"
author: BlueHopper6
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: fd4705ccb3a77ccc146c6b2c32254adae19c6bc3
verdict: request-changes
---

# PR Review: fix(core-lib): resolve OPEN_NAVIGATOR_DATABASE_URL, close bronze conns, and prevent cache poisoning

## Summary

Automated review (#648) for PR #5417 on `fix/5416-core-lib-db-and-cache`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/db/engine.py`
- `packages/core-lib/src/core_lib/jurisdictions/jurisdiction_id.py`
- `packages/core-lib/tests/test_db_engine_and_jurisdiction_cache.py`

## CI Status

See the PR checks on `fd4705ccb3a7`.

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
