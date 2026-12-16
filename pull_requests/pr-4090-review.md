---
pr: 4090
branch: fix/4089-source-load-dates
title: "fix(batch-jobs): show when each data source was last loaded, for every source we load"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 6c168caba807d2c5d773a98e5f38e573abc41cc4
verdict: approve
---

# PR Review: fix(batch-jobs): show when each data source was last loaded, for every source we load

## Summary

Automated review (#648) for PR #4090 on `fix/4089-source-load-dates`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/source_refresh.py`
- `api/batch_jobs/source_table_stats.py`
- `api/routes/batch_job_sources.py`
- `packages/ingestion/src/ingestion/sources/registry.py`
- `packages/ingestion/src/ingestion/sources/registry.yaml`
- `packages/ingestion/tests/test_source_registry.py`
- `tests/test_batch_job_sources_1623.py`
- `tests/test_source_table_stats_4089.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/DataSourcesPanel.tsx`
- `web_app/src/components/batch/dataSourcesLogic.test.ts`
- `web_app/src/components/batch/dataSourcesLogic.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-source-refresh.md`

## CI Status

See the PR checks on `6c168caba807`.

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
