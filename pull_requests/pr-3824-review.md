---
pr: 3824
branch: feat/1292-kpi-drill-paging
title: "feat(api): offset and total on the data center sites, agenda, job-claims and projects lists"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: feat(api): offset and total on the data center sites, agenda, job-claims and projects lists

## Summary
This is the first part of #1292 (Refs). Four data center list endpoints get a bound `offset` and a `total` that counts the rows the list holds for its filters. That is what the later UI drill needs for "the list adds up to the tile". First-page SQL is unchanged, so existing callers and tests are unaffected. Under `when=all`, the agenda total counts undated rows, which upcoming + past would miss. Verdict: approve.

## Scope of Change
- Files changed: 5 (+156 / -13, of which `api.types.ts` is generated)
- Areas touched: api, tests, web_app (generated types), web_docs
- Commits: f6a0205 feat(api): offset and total on the data center sites, agenda, job-claims and projects lists
- Range reviewed: `bea129f72b9a..f6a0205`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (types regenerated) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. `total` comes from the same count queries the counts already use, and it is null (not 0) when the table is missing.
- Personal data: clean. No new row fields, and the responses still go through `redact_response` where they did before.
- Destructive data changes: clean.

## Strengths
- `offset_sql` binds the value and only adds a placeholder after LIMIT, so placeholder numbering stays correct across scope filters (`place_match` included).
- The totals reuse the queries that already run. Only the agenda counts query gains one column.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #1292 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | Null when unknown |
| Docs with the change | Yes | `data-stories.md` |
| Privacy | Yes | |

## Test Coverage
- New `tests/test_api_data_center_drill_paging_1292.py` (4 tests), plus the existing data center suites: 220 passed, 5 skipped, run locally.
- Not run: totals against the local warehouse.

## Verdict
approve. Merge once the required checks are green.
