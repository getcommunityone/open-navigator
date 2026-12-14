---
pr: 3480
branch: fix/3475-videos-row-by-platform
title: "fix(batch-jobs): the Videos row counts every video we hold, by platform (#3475)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): the Videos row counts every video we hold, by platform (#3475)

## Summary

The `/admin/batch-jobs` Videos row counted YouTube caption-fetch stamps, most of which are on videos whose transcript
came from LocalView, so Transcripts (every source) read bigger than Videos. The PR adds `_held_videos_by_state`,
which counts each meeting video once with a line per platform. The sources are YouTube (catalogued, LocalView or a
transcript row), Open Publica meetings by `source_url` host and hand-saved recordings. Live on the local warehouse it
gives 491,391 videos against 366,424 transcripts. The Filters, the cache and the fallback match the #3005 counts.
There are no blocking findings, and one test name was corrected on the branch. Approve with nits.

## Scope of Change

- Files changed: 5 (4 code/docs + this review)
- Areas touched: api, web_app, web_docs, tests
- Commits: c7bdb9028 fix(batch-jobs): the Videos row counts every video we hold, by platform (#3475); merge of
  origin/main; the CI bot's review stub; the test rename plus this review
- Range reviewed: `origin/main...HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | Pending when written. Merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The figures in the doc are counted from the local warehouse on 2026-12-13. The test
  numbers are fixtures in tests only.
- Personal data: clean (counts by platform and state only).
- Destructive data changes: clean (read-only SELECTs).

## Strengths

- The SQL legs are deduped by index-backed `NOT EXISTS`. The reviewer verified one row per video in each source table
  and no fan-out from the crosswalk (757 rows, 757 distinct `government_id`).
- Filter params `(jid, jid, state, state)` match the placeholders. The ALL rollup includes state-less rows, as
  Transcripts does.
- The doc says what changed, why, and that the Transcripts total is not videos held.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- `tests/test_batch_job_stage_report_cohort.py:277`: the test name claimed it proved the Open Publica dedupe, but it
  checks the SQL shape against a mocked cursor. **Fixed on the branch:** renamed to
  `test_videos_sql_skips_held_youtube_ids_in_the_openpublica_leg_and_takes_the_filter`. The dedupe was verified live
  instead: YouTube-sourced Open Publica meetings all carry a `video_id` (6,916 of 6,916), and none survived the dedupe
  in the live count.

### 🔵 Nits / suggestions (Minor)

- `api/batch_jobs/batch_job_db.py` `_stage_rows`: a per-scope fallback to the caption stamps could in principle mix
  meanings within one report. Verified it can't: the stamps come from the same `bronze_event_youtube` rows, grouped by
  the same `COALESCE(state_code, '??')`, that the YouTube leg counts under the same Filter. So a scope with stamps
  always has videos, and only a failed query falls back, for every scope at once.
- The manual-recording leg passes its `platform` through. The UI falls back to the raw key for a platform with no
  label. That's fine while only Facebook exists.
- `BatchJobStatusPage.tsx:2644`: the per-state grid shows breakdowns only for Discover, so the platform lines appear
  on the main stage card only. That's intentional.
- The Videos row keeps `failed` = YouTube caption errors. That matches the issue's contract and the `failTitle`.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first, four parts, story | ✅ | #3475, OPS-12.3, Jira SCRUM-2269 |
| Branch / PR naming, Closes | ✅ | `fix/3475-videos-row-by-platform`, `Closes #3475` |
| No fabricated data | ✅ | Live counts only |
| Docs with the change | ✅ | `batch-jobs-stage-counts.md` |
| Admin page location | ✅ | Batch jobs is a warehouse pipeline page (AGENTS.md exception, #3473) |
| Tests | ✅ | Three new tests; the old row's fallback is covered |
| Conventional Commits | ✅ | |

## Test Coverage

`tests/test_batch_job_stage_report_cohort.py`: 10 passed locally. With `test_batch_job_dashboard_slim.py` and
`test_api_batch_jobs.py`: 17 passed. Live `dashboard_stage_report()` checked national and AL. Left to CI: `tsc` and
the web_app build, the docs build and the other batch-job test files, which timed out locally under another
session's load average of 75.

## Verdict

approve-with-nits: merge once the required checks are green.
