---
pr: 3653
branch: fix/3404-stats-warehouse-counts
title: "fix(stats): count /api/stats from served gold models and add kind breakdowns"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: fe9d46e26354e492dea612ad0ba52363fb10f6a7
verdict: approve
---

# PR Review: fix(stats): count /api/stats from served gold models and add kind breakdowns

## Summary

Automated review (#648) for PR #3653 on `fix/3404-stats-warehouse-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/stats_neon.py`
- `dbt_project/contracts/jurisdiction_state_aggregate.odcs.yaml`
- `dbt_project/models/marts/_schema_jurisdiction_state_aggregate.yml`
- `dbt_project/models/marts/jurisdiction_state_aggregate.sql`
- `pull_requests/pr-3653-review.md`
- `tests/test_api_stats_warehouse_3404.py`
- `web_docs/docs/dbt/stats-pipeline.md`
- `web_docs/docs/development/stats-aggregate-sources.md`

## CI Status

See the PR checks on `fe9d46e26354`.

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
