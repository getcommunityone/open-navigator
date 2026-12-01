---
pr: 1618
branch: fix/1617-stats-route-hardening
title: "fix(api): offload blocking DB queries, fix connection leaks, and bound cache in stats route"
author: BlueHopper6
reviewed_at: 2026-12-01
reviewer: github-actions
head_sha: 753a16cea53f14219c9dd964867696f796853396
verdict: request-changes
---

# PR Review: fix(api): offload blocking DB queries, fix connection leaks, and bound cache in stats route

## Summary

Automated review (#648) for PR #1618 on `fix/1617-stats-route-hardening`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/stats.py`
- `tests/test_stats_route.py`

## CI Status

See the PR checks on `753a16cea53f`.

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
