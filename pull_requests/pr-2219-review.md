---
pr: 2219
branch: feat/2206-seo-detail-pages
title: "feat(seo): detail pages get their own title, description, body text and sitemaps"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(seo): detail pages get their own title, description, body text and sitemaps

## Summary

The PR gives each meeting, committee, decision and bill page its own server-rendered title, description, canonical, breadcrumbs and fallback body text, read from `public`. It adds `/sitemap-<kind>-<n>.xml` files (50,000 URLs each), makes `/bodies/` indexable, and takes the topic `<select>` out of the story page's `<h1>`.

A read-only reviewer traced the SQL against the dbt models and found no blocking defects. It found four should-fix items, all fixed in the follow-up commit:

1. Decisions and bills from student-event meetings were not filtered.
2. The lookup used an unindexed `meeting_body.event_meeting_id`.
3. One failure paused every lookup for 30 s.
4. The sitemaps used deep `OFFSET` paging.

Verdict: approve-with-nits. The SQL has not run against the live warehouse from this session, so the owner should check one meeting page and `/sitemap.xml` after deploy.

## Scope of Change

- Files changed: 10 (api 3, tests 1, web_app 4, web_docs 1, pull_requests 1)
- Areas touched: api / web_app / web_docs
- Commits:
  - 86c531d feat(seo): detail pages get their own title, description, body text and sitemaps
  - (follow-up) fix(seo): filter student-event decisions and bills, index-friendly lookups, keyset sitemap files
- Range reviewed: `c69bf87..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | success on db8fc8b |
| Documentation Build | success on db8fc8b |
| Backend Tests | running on db8fc8b; re-runs on the follow-up |
| API Types | running on db8fc8b (no schema change: the new routes are `include_in_schema=False`) |
| PR conventions | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Every title and description value comes from a warehouse row. Missing values are dropped, not filled in, and tests check this (`test_meeting_with_missing_values_leaves_them_out_rather_than_invent_them`). Counts on committee pages are `governing_body.meeting_count`.
- **Personal data:** clean. No speaker names are read. Person pages are not in any sitemap. Student-event meetings, and the decisions and bills taken from them, get `noindex` and are not listed. The pre-existing `/person/` indexable prefix is tracked in #2224.
- **Destructive data changes:** none. No dbt or warehouse change.

## Strengths

- **Same tables as the pages:** lookups read the tables the detail endpoints use and never block a page. There is a 1.5 s timeout, a one-hour cache and a pause only after repeated failures.
- **Pure builders:** the title builders are tested without a database, covering escaping, clipping, missing values and noindex.
- **H1 fix:** the controls stay identical. Only the heading element changes, and CSS uses class selectors only (verified).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

All four were raised by the reviewer, verified, and fixed in the follow-up commit:

1. **Student-event filter on decisions and bills.** `api/seo_detail.py` DECISION_SQL and BILL_SQL had no student-event check, and their sitemap queries had no filter.
   - Fix: both queries return `is_public_meeting`, and `decision_meta`/`bill_meta` send `noindex` when it's false. The sitemap base queries carry the predicate.
   - Tests: `test_student_event_decision_and_bill_are_noindex` and `test_sitemap_queries_keep_student_events_and_people_out`.
2. **Unindexed `meeting_body.event_meeting_id`.** The indexes in `meeting_body.sql` don't include it.
   - Fix: the lookups match on `meeting_body.video_id`, which is indexed.
   - Test: `test_detail_sql_reads_student_flag_and_uses_indexed_video_id`.
   - Follow-up for the index itself: #2223.
3. **A single failure paused all lookups.**
   - Fix: the pause now starts after `DETAIL_FAILS_BEFORE_PAUSE` (3) consecutive failures, and a missing record is cached for 10 minutes rather than an hour.
   - Tests: `test_one_slow_lookup_does_not_pause_the_others` and `test_warehouse_down_keeps_the_default_and_backs_off`.
4. **Deep `OFFSET`.**
   - Fix: file start ids are computed once an hour with `row_number()`, and each file reads `id >= start AND id < next_start`.
   - Test: `test_sitemap_chunks_page_by_start_id_not_offset`.

### 🔵 Nits / suggestions (Minor)

- `routes.json` still has `/person/` in `indexablePrefixes`. This predates the PR and is tracked in #2224.
- A missing record is served with HTTP 200 and `noindex`, like every SPA route. That's acceptable; a real 404 for the shell is out of scope.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2206 has all four parts. The branch is `feat/2206-…`. The PR says `Closes #2206`. Follow-ups: #2216, #2217, #2218, #2223, #2224 |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | See the scans |
| New Python in `packages/` | ✅ | API module only; nothing in `scripts/` |
| dbt for transformations | ✅ | Read-only SELECTs that mirror the endpoints; no JSONB extraction |
| Naming | ✅ | Uses `state_code` and `state` |
| Keys | n/a | No model change |
| Scope label matches filter | n/a | |
| Docs | ✅ | `web_docs/docs/operations/seo-sitelinks.md` |
| Telemetry and logging | ✅ | Span on the new sitemap route; loguru warnings |
| Tests | ✅ | 21 new backend tests and 2 new frontend tests |

## Test Coverage

Run locally on Python 3.11, as in CI:

- `pytest tests/test_seo.py`: 48 passed.
- Full `pytest`: 4707 passed, 94 skipped (on 86c531d).
- `ruff check` is clean.
- `npx tsc --noEmit` passes.
- `vitest`: 261 passed on stance, story, matrix and RouteMetaSync.

Not covered: the SQL against a live warehouse, since none is reachable from this session.

## Verdict

**approve-with-nits.** Check one meeting page's source and `/sitemap.xml` on production after deploy.
