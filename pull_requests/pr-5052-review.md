---
pr: 5052
branch: feat/5051-discover-large-cities
title: "feat(discover): cities of 100,000+ as the default launch goal, recent meetings count as found (#5051)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: subagent (general-purpose, read-only) and coordinator
head_sha: 820ab50d3
verdict: approve-with-nits
---

# PR Review: feat(discover): cities of 100,000+ as the default launch goal, recent meetings count as found (#5051)

## Summary
The PR adds a "Cities 100,000+" Filter (`cohort=large_cities`) to Batch jobs and makes it the default. It counts a place
as found when it has meetings on 2+ dates in the last 30 days (recorded meetings, or government items in the Internet
Archive), counts a VidNavigator search that answered as a finished search, and has job-watch trigger auto-resume
every 15 minutes. The first read found two Important problems: Backfill ignored the new cohort, and non-government
archive.org items counted as found. Both are fixed in 820ab50d3, with tests, along with three Minor findings. Verdict:
approve-with-nits.

## Scope of Change
- Files changed: 17 (+491 / -62, excluding `api.types.ts` and this file)
- Areas touched: api / web_app / web_docs / packages (scrapers, core-lib) / tests
- Commits:
  - a5a5a7fb1 feat(discover): cities of 100,000+ as the default launch goal, recent meetings count as found (#5051)
  - 80e2f370e docs(pr-5052): auto-write rubric review [skip review]
  - 820ab50d3 fix(discover): backfill honours large_cities, government archive items only, review fixes (#5051)
- Range reviewed: `origin/main..820ab50d3`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (pre-commit secret hooks passed; no keys in the diff).
- Fabricated data: clean. `LARGE_CITY_MIN_POPULATION` is a filter threshold, not a displayed figure. Every count comes from the warehouse.
- Personal data: clean. Only jurisdiction ids and meeting dates. job-watch logs step names only.
- Privacy and data ethics: clean. No new scraping path. VidNavigator use follows the owner's decision in `vidnavigator-youtube-search.md`.
- Nonprofit and neutral: not applicable (admin pipeline page).
- Destructive or bulky data changes: clean.

## Strengths
- Reuses the existing place-cohort path (`data_centers`), so the Filter, the launch, the plan and the stage report move together. The scope label matches the filter.
- The found rule lives in `held_places`, which both the Discover row and the misses list read.
- A failed VidNavigator call still leaves the place unstamped. Only an answer counts.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
Both are fixed in 820ab50d3:
- `api/routes/batch_jobs.py` (backfill argv) and `backfill_transcripts.py:497` handled only `data_centers`, so Backfill under the new default ran on every place in the cohort's states. Verified by reading both. Fixed with `cohort in JURISDICTION_COHORTS` and `cohort_jurisdiction_ids`; the test asserts `--cohort large_cities` in the backfill argv.
- `held_places._RECENT_LEGS` counted every archive.org item. In the last 30 days, 7,018 items are neither government-made nor matched to a meeting video (local query). Fixed with `WHERE is_government_meeting OR in_meeting_video_jurisdiction`, pinned by a test.

### 🔵 Nits / suggestions (Minor)
Fixed:
- `note_reject(..., "quotaExceeded")` fired for places VidNavigator searched; it is now skipped when VidNavigator answered.
- `poke_auto_resume` could raise on a non-object JSON answer; it now returns False. Its timeout is now 30 s, and it runs after `check()` so alerts never wait on it.
- No test covered `_stage_report_filters("large_cities")` or `cohort_state_codes("large_cities")`; one was added.

Open:
- The recent-meetings subquery adds about 220 ms to every dashboard summary (local measure). Cache it if the page polls get slow.
- A place stamped by a VidNavigator search waits the 60-day recheck window for its next Google search. This is intended and documented.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #5051 has all four parts; branch `feat/5051-…`; `Closes #5051`; Jira SCRUM-2970 under OPS-2.1 |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | Nothing added to `scripts/` |
| dbt for transformations | ✅ | Read-only SELECTs for scoping, like the existing held-places legs |
| Naming / Keys / Calendar years | n/a | No model changes |
| Scope label matches filter | ✅ | URL `?cohort=`, label and API scope move together |
| Docs | ✅ | `batch-jobs-discover.md`, `vidnavigator-youtube-search.md`, `job-alerts.md` |
| Telemetry and logging | ✅ | loguru in packages |
| Tests | ✅ | New tests fail without the change (VidNavigator stamp, skip_jids, cohort argv, archive filter) |
| Shared libraries | ✅ | scrapers, core-lib and api suites run |

## Test Coverage
Run locally: the Discover, cohort, batch-jobs, launch, backfill and job-watch suites, 636 passed and 7 skipped;
`npx tsc --noEmit` clean; `vite build` succeeds; `ruff check` finds nothing new beyond the files' existing
`Optional`/`List` style. ESLint's one error at `BatchJobStatusPage.tsx:2002` is on main already. The docs site was not
built locally (AGENTS.md); CI builds it.

## Verdict
approve-with-nits: merge once the required checks are green.
