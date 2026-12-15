---
pr: 3499
branch: feat/3493-diarized-step
title: "feat(batch-jobs): a Speaker-labelled transcripts (Gemini) step follows Transcripts"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 039639c84a487f79d7539098823fe0c20f697bf0
verdict: approve
---

# PR Review: feat(batch-jobs): a Speaker-labelled transcripts (Gemini) step follows Transcripts

## Summary

Automated review (#648) for PR #3499 on `feat/3493-diarized-step`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `tests/test_batch_job_stage_report_cohort.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## CI Status

See the PR checks on `039639c84a48`.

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
