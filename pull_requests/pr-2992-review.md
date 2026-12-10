---
pr: 2992
branch: feat/2988-batch-days-window
title: "feat(batch-jobs): Last N days window for every step, with a count before launch"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 387a25e1b9de6c6de1f5498646b1b39b9113eb6a
verdict: approve
---

# PR Review: feat(batch-jobs): Last N days window for every step, with a count before launch

## Summary

Automated review (#648) for PR #2992 on `feat/2988-batch-days-window`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/launch_preview.py`
- `api/routes/batch_jobs.py`
- `packages/llm/src/llm/gemini/browser_policy_analysis.py`
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py`
- `packages/scrapers/scripts/youtube_run_priority_states_last_n.sh`
- `packages/scrapers/src/scrapers/youtube/backfill_jurisdiction_transcripts.py`
- `tests/test_batch_job_days_window_2988.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/LaunchWindowControls.tsx`
- `web_app/src/components/batch/launchWindowLogic.test.ts`
- `web_app/src/components/batch/launchWindowLogic.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-days-window.md`

## CI Status

See the PR checks on `387a25e1b9de`.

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
