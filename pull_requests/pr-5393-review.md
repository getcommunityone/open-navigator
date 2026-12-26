---
pr: 5393
branch: fix/5392-batch-jobs-live-gemini-status
title: "fix(batch-jobs): show live Gemini running status, 24h speaker count, and accurate Stage 5 trigger"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: Independent Reviewer PR 5393 (pro)
head_sha: 6bcae9213
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): show live Gemini running status, 24h speaker count, and accurate Stage 5 trigger

## Summary

Independent review against `.claude/review-rubric.md` for PR #5393 on `fix/5392-batch-jobs-live-gemini-status`
(closes #5392, Jira `SCRUM-3118`, story `OPS-2.1`), refining the automated heuristic review.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/routes/batch_jobs.py`
- `tests/test_batch_job_gemini_live_status_5392.py`
- `web_app/src/components/batch/stageReporting.ts`
- `web_app/src/components/batch/stageReporting.test.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-stage-counts.md`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean after follow-up commit applying `_API_KEY_RE.sub("<key>", ...)` (matching `_speakers_log`) to `gemini-free-daily`'s `last_line` on `GET /api/batch-jobs/launch`.
- Fabricated data: clean (all counts derive from `bronze.bronze_meeting_pass2_turn` and timestamps/lines from `free_daily.log`).
- Personal data / privacy: clean.
- Nonprofit & neutral: clean.
- Destructive or bulky data changes: clean (read-only queries and log reads).
- Brand name: clean (zero `"Open Navigator"` strings in changed files).

## Verification

- `ruff check tests/test_batch_job_gemini_live_status_5392.py` — passed
- `pytest -q tests/test_batch_job_gemini_live_status_5392.py tests/test_batch_job_started_outside_3902.py` — `6 passed` (including bare `AQ.` token redaction and trailing-blank skipping)
- `npx tsc --noEmit` — passed (0 errors)
- `npx vitest run src/components/batch/stageReporting.test.ts` — `10 passed`

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- `api/routes/batch_jobs.py:1832-1841`: **Fixed on branch** — applied `_API_KEY_RE.sub("<key>", ...)`, skipped blank trailing lines, and capped `last_line` at `[:300]`.

### 🔵 Nit (Minor)

1. `api/routes/batch_jobs.py:1898-1900` / `BatchJobStatusPage.tsx:2019-2023`: Pre-existing `#3902` `pageJobsBusy(0, true, 1)` returns `false` when `outsideSteps.size === 1` (`liveRunningRows` still gates `canRunAll`).
2. `web_app/src/pages/BatchJobStatusPage.tsx:2508`: `"Running, started outside this page."` subtitle won't render on row 4 because `transcripts_diarized` is absent from `stageStep`.
3. `api/batch_jobs/batch_job_db.py:1104-1108`: `MAX(loaded_at)` counts both newly loaded and refreshed/re-upserted meetings in the last 24h (matches `_diarized_by_state`).

## Verdict

**approve-with-nits**
