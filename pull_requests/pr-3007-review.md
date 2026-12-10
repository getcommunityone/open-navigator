---
pr: 3007
branch: fix/3005-batch-stage-counts
title: "fix(batch-jobs): count every transcript source and Jev readings on the stage rows"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(batch-jobs): count every transcript source and Jev readings on the stage rows

## Summary
Three rows on `/admin/batch-jobs` counted only the old YouTube → Gemini stamps, which made the page look days old while
runs were live:
- Transcripts showed 156k of the 362k held.
- Analysis light showed 8k while Jev had read 40k meetings.
- Discover called every place without a channel a failure.

The PR counts every transcript source (each meeting once), Jev readings or lite stamps, and the Open Publica places,
and caches the two slow whole-table counts for two minutes. The reviewer found no Critical issues. The one Important
point (a NULL `transcript_source`) and a time-zone nit are fixed on the branch. Approve with nits.

## Scope of Change
- Files changed: 5 (+~400 / -~30, excluding this review)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - 6bf94efff fix(batch-jobs): count every transcript source and Jev readings on the stage rows (#3005)
  - 06da59783 fix(batch-jobs): null transcript_source counts as a caption; compare stamps in one time zone (#3005)
- Range reviewed: `origin/main...d5eb3b9e1`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass on 6bf94efff; rerunning on the head commit |
| Documentation Build | pass on 6bf94efff; rerunning on the head commit |
| Backend Tests | rerunning on the head commit |
| API Types | rerunning on the head commit |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean, and the pre-commit secret hooks passed.
- **Fabricated data:** clean. Every count is read from warehouse tables, and a missing table falls back to the old
  counts (empty breakdown), never to a stand-in number.
- **Personal data:** clean. Counts only, no names.
- **Destructive data changes:** none. Read-only SELECTs.

## Strengths
- Each meeting counts once across sources: the Open Publica leg uses `NOT EXISTS` against the YouTube transcript table.
- A jurisdiction Filter excludes LocalView-only videos rather than inflating the cohort, which keeps #683's rule.
- Every figure in the PR was measured on the local warehouse for three cohorts.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **Fixed: NULL `transcript_source`.** `api/batch_jobs/batch_job_db.py`, held_transcripts query. A NULL source would
  have counted as neither YouTube nor LocalView. The local warehouse has no NULL rows (checked with a group-by), but
  the column is nullable. It's now wrapped in `COALESCE`.

### 🔵 Nits / suggestions (Minor)
- **Fixed: time zones in last-activity.** `_iso_ts` converts aware timestamps to local naive time, so "last activity"
  compares like with like.
- **No single-flight lock.** The cache has none, so when it expires, concurrent polls each run the slow counts once. An
  empty result (a database without these tables) isn't cached, and its fast failing queries rerun on each poll.
  Acceptable for an admin page.
- **State-less rows.** The ALL row includes transcripts with no state (3 locally) and LocalView rows with none, so ALL
  can exceed the sum of the state rows. This is intended, and the docs page says so.
- **New broad excepts.** Four new `except Exception` blocks (BLE001) follow the file's existing degrade-to-zeros
  pattern.
- **LocalView join.** `lv.datasource_id` has a unique index (`uq_localview_datasource_id`), so the join is indexed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | fix/3005-…, Closes #3005; the issue has all four parts |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | API module change only |
| dbt for transformations | ✅ | Counting only, no transformation |
| Naming | ✅ | |
| Keys | n/a | No model change |
| Calendar years | n/a | |
| Scope label matches filter | ✅ | Cohort filters reach all four new queries (tested) |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `web_docs/docs/development/batch-jobs-stage-counts.md` |
| Telemetry and logging | ✅ | Uses the module's logger, like its neighbours |
| Tests | ✅ | 4 new tests: every source once, Jev or lite once, the Open Publica places line, filter propagation |
| Shared libraries | n/a | |

## Test Coverage
- `pytest` on the batch job suites: 117 passed, 2 skipped; the cohort and discover tests rerun after the fixes: 11 passed.
- `npx tsc --noEmit`: clean.
- `ruff check`: no new typing or style findings beyond the four BLE001 above.
- Not tested: the page in a browser. The local API serves main, so it's checked after merge. The TSX has no unit
  test; the reviewer traced the JSX structure.

## Verdict
approve-with-nits: merge once the required checks are green on the head commit.
