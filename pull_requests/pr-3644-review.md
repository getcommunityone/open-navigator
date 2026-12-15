---
pr: 3644
branch: feat/3640-batch-job-run
title: "feat(batch-jobs): record every run and its duration on batch_job_run"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: f849194c887b882fd96473ceb31b4a5369eb2df1
verdict: approve
---

# PR Review: feat(batch-jobs): record every run and its duration on batch_job_run

## Summary

Automated review (#648) for PR #3644 on `feat/3640-batch-job-run`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/routes/deployments.py`
- `packages/core-lib/src/core_lib/batch_job_run.py`
- `packages/core-lib/tests/test_batch_job_run.py`
- `packages/hosting/scripts/neon/migrations/121_batch_job_run.sql`
- `packages/hosting/src/hosting/deploy/run_deployment.py`
- `packages/llm/src/llm/usage/load_bronze.py`
- `web_app/src/api/deployments.ts`
- `web_app/src/components/DeploymentPanel.tsx`
- `web_docs/docs/development/batch-job-run.md`
- `web_docs/docs/development/batch-load-tab.md`
- `web_docs/docs/development/llm-usage-tracking.md`

## CI Status

See the PR checks on `f849194c887b`.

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
