---
pr: 2349
branch: perf/2345-no-exclusive-locks
title: "perf(dbt): table swaps wait and retry for readers instead of rolling back"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 2601f03a348a100a8d496f19e84dac57ef6884d0
verdict: approve
---

# PR Review: perf(dbt): table swaps wait and retry for readers instead of rolling back

## Summary

Automated review (#648) for PR #2349 on `perf/2345-no-exclusive-locks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/preserve_dependent_views.sql`
- `dbt_project/macros/swap_guard.sql`
- `tests/test_dbt_preserve_views_940.py`
- `web_docs/docs/development/non-blocking-table-rebuilds.md`

## CI Status

See the PR checks on `2601f03a348a`.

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
