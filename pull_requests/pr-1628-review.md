---
pr: 1628
branch: feat/1623-data-source-refresh
title: "feat(batch-jobs): refresh public data sources from the batch-jobs page"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: github-actions
head_sha: 27bc7efa46a1f5b8880c57e49a843ff5a7295eaa
verdict: request-changes
---

# PR Review: feat(batch-jobs): refresh public data sources from the batch-jobs page

## Summary

Automated review (#648) for PR #1628 on `feat/1623-data-source-refresh`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/source_refresh.py`
- `api/main.py`
- `api/routes/batch_job_sources.py`
- `packages/ingestion/src/ingestion/localview/download.py`
- `packages/ingestion/src/ingestion/sources/__init__.py`
- `packages/ingestion/src/ingestion/sources/registry.py`
- `packages/ingestion/src/ingestion/sources/registry.yaml`
- `packages/ingestion/src/ingestion/sources/run_refresh.py`
- `packages/ingestion/tests/test_localview_download.py`
- `packages/ingestion/tests/test_run_refresh.py`
- `packages/ingestion/tests/test_source_registry.py`
- `tests/test_batch_job_sources_1623.py`
- `tests/test_source_refresh_gates_1623.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/DataSourcesPanel.tsx`
- `web_app/src/components/batch/dataSourcesLogic.test.ts`
- `web_app/src/components/batch/dataSourcesLogic.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/data-source-refresh-plan.md`
- `web_docs/docs/development/data-source-refresh.md`

## CI Status

See the PR checks on `27bc7efa46a1`.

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
