---
pr: 5041
branch: fix/1752-yearly-totals-rebuild
title: "fix(dbt): align yearly meeting totals with the recorded catalog"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(dbt): align yearly meeting totals with the recorded catalog

## Summary
`int_trending_term__meeting` now counts the same recorded meetings as `recorded_meeting_year`. After a local rebuild, both tables hold 53,640 meetings in 2025 and 77,699 in 2026, and the year-over-year API matches `topic_meeting_year`. The jurisdiction-year join is rebuilt one state at a time so it stays under the 5 GB temp-file guard. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 8 (+154 / -41)
- Areas touched: dbt_project / web_docs / nightly crawl command
- Commits: 00a6fe3e5 fix(dbt): align yearly meeting totals with the recorded catalog
- Range reviewed: `4fdc6f230..00a6fe3e5`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. Guns yearly figures in the docs are local-warehouse counts from 2026-12-20, rechecked 2026-12-21.
- Personal data: clean
- Destructive data changes: clean. Local warehouse table rebuilds only; `temp_file_limit` is unchanged.

## Strengths
- The meeting base now uses the same catalog, meeting key, and student-event rules as `recorded_meeting_year`.
- A dbt test fails the nightly publish path when the yearly totals drift.
- State batches keep the expensive transcript join under the existing 5 GB temp-file guard.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- An unbatched `dbt run --select int_trending_term__jurisdiction_year` still attempts every state at once and can hit `temp_file_limit`. The docs now say to pass `trending_jy_state`.
- After the rebuild, `public.trending_term` plus evidence is 3.53 MB, over the 3 MB test cap from #1487. That is outside the yearly-total checks.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #1752 |
| dbt for transformations | yes | |
| Docs | yes | |
| Tests | yes | New dbt test plus existing pytest checks |
| temp_file_limit guard | yes | Batching, not raising the limit |

## Test Coverage
Local: guarded rebuild of the meeting base, 51 state batches, downstream trending marts, pytest yearly-total checks (34 passed; serving-size cap still fails), dbt yearly-total and privacy tests, docs build.

## Verdict
approve-with-nits. Merge when required CI is green.
