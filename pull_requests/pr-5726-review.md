---
pr: 5726
branch: feat/5706-speaker-steps
title: "feat(api): the batch jobs page lists every source of speaker labels, and archive.org transcripts (#5706)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 87757a01b28c99673d00e5af4232372d81b7b2ff
verdict: approve
---

# PR Review: feat(api): the batch jobs page lists every source of speaker labels, and archive.org transcripts (#5706)

## Summary

Automated review (#648) for PR #5726 on `feat/5706-speaker-steps`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/routes/batch_jobs.py`
- `dbt_project/models/staging/_staging.yml`
- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/tests/test_ntfy_4904.py`
- `packages/ingestion/src/ingestion/youtube/vidnavigator_speakers.py`
- `tests/db/test_speaker_sources_5706.py`
- `tests/test_batch_job_daily_reporting.py`
- `tests/test_batch_job_gemini_live_status_5392.py`
- `tests/test_batch_job_stage_report_cohort.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/SpeakerSources.test.tsx`
- `web_app/src/components/batch/SpeakerSources.tsx`
- `web_app/src/components/batch/stageReporting.test.ts`
- `web_app/src/components/batch/stageReporting.ts`
- `web_app/src/components/batch/stageTable.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `87757a01b28c`.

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
