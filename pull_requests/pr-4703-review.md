---
pr: 4703
branch: perf/2137-openstates-bills-cte
title: "perf(openstates): replace correlated child subqueries with single-pass CTEs (#2137)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 95bcccb2afc22bcc5fee95373df91aee067ef731
verdict: approve
---

# PR Review: perf(openstates): replace correlated child subqueries with single-pass CTEs (#2137)

## Summary

Automated review (#648) for PR #4703 on `perf/2137-openstates-bills-cte`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/openstates/bills.py`
- `packages/ingestion/tests/test_openstates_bills.py`

## CI Status

See the PR checks on `95bcccb2afc2`.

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
