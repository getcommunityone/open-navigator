---
pr: 3724
branch: fix/678-batch-cohort-timing
title: "fix(batch-jobs): stage timing follows the cohort; label national totals and batch plans"
author: claude (cloud worker 4)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): stage timing follows the cohort; label national totals and batch plans

## Summary
With a cohort selected, the stage report's timing (pace, last file, ETA) now reads the same filtered rows as the
stage funnel, so a Data centers view no longer shows the national pace. Headline totals and running-batch plans stay
national by design and are now labelled on the page and documented. Tests cover the three filter cases and the plan
cache. Approve with nits.

## Scope of Change
- Files changed: 5 (+~120 / -6)
- Areas touched: api, web_app, web_docs, tests
- Commits: 46f8a00d6 fix(batch-jobs): stage timing follows the cohort; label national totals and batch plans
- Range reviewed: `474608704..46f8a00d6`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Read-only SQL; the new UI line states scope in words, no numbers.

## Strengths
- No cohort keeps the old SQL and `params=None`, so the national dashboard is unchanged.
- The filter values are bound parameters; only fixed column and table names are formatted into the SQL.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `api/batch_jobs/batch_job_db.py` `_stage_timing`: the transcripts leg uses `video_id IN (SELECT … FROM bronze_event_youtube …)`;
  LocalView-only transcripts (no YouTube row) drop out of a cohort's pace. That matches the stage rows, where a
  jurisdiction filter matches only `bronze_event_youtube` rows (#683).
- Not exercised against the warehouse here; the SQL is checked through the mocked cursor. Worth one look at
  `/admin/batch-jobs?cohort=data_centers` after merge.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/678-…`, `Closes #678` |
| Conventional Commits | Yes | |
| Scope label matches filter | Yes | the page now says which numbers follow the Filter and which are national |
| Admin pages in agile-navigator | Yes | batch jobs works on the `open_navigator` warehouse (AGENTS.md exception) |
| Docs | Yes | `batch-jobs-data-centers-cohort.md` |
| Tests | Yes | 4 new tests |

## Test Coverage
Ran `pytest tests/test_batch*.py tests/test_discover_misses_1592.py` (147 passed, 2 skipped) and `npx tsc --noEmit`.

## Verdict
approve-with-nits
