---
pr: 1657
branch: feat/1592-discover-misses-drilldown
title: "feat(batch-jobs): drill into the jurisdictions Discover could not find a channel for"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: api-specialist subagent (read-only) and coordinator verification; supersedes the automated #648 pass
verdict: approve-with-nits
---

# PR Review: feat(batch-jobs): drill into the jurisdictions Discover could not find a channel for

## Summary
Adds `/admin/batch-jobs/discover-misses`, opened from the Discover row's failed badge with the same cohort and state,
and `GET /api/batch-jobs/discover-misses` listing each jurisdiction still missing a YouTube channel with its status,
last search, handles tried, candidates, website and last error. The reviewer traced the SQL against
`pipeline_stage_report` and found the total equals the badge on every path; a read-only live check confirmed it
(priority 4,736, data_centers 258, all 33,964, and per state). Six minor findings were verified and fixed in
9f40592b; two Important ones (report re-run for the state list, invariant not run in CI) are non-blocking and filed
as #1658 and #1659. Approve with nits.

## Scope of Change
- Files changed: 9 (about +830 / -3, including this review)
- Areas touched: api / web_app / web_docs
- Commits:
  - 62bfdb4f feat(batch-jobs): drill into the jurisdictions Discover could not find a channel for
  - 9f40592b fix(batch-jobs): stable discover-misses paging, literal search, URL offset
- Range reviewed: `52163306..9f40592b`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending on head (see PR) |
| Documentation Build | pending on head |
| Backend Tests | pending on head |
| API Types | pending on head |
| PR conventions | ✅ (first commit) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean (no keys, tokens or credentialed URLs in the diff).
- **Fabricated data:** clean. Every value comes from the scraped bronze row; missing fields render `—`.
- **Personal data / privacy:** clean. Public jurisdictions and their official websites only.
- **Destructive changes:** none. Read-only SQL; the page never adds the missing `channel_checked_at` column.

## Strengths
- Sort and status allow-lists validated before any SQL, with a test asserting no SQL is reached.
- The shared-geoid duplication risk is handled deliberately (LATERAL `LIMIT 1` on the all-cohort path).
- Degrades to "unknown" when rebuilt tables lack `channel_checked_at` instead of failing.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `api/batch_jobs/discover_misses.py` (ALL scope): runs the full `pipeline_stage_report` only for its state list on
  every request. Verified by reading; the live call is acceptable today. Follow-up #1658.
- `tests/test_discover_misses_1592.py`: total==badge and status classification need a warehouse and skip in CI
  (`TEST_PG_DSN` must never be the live DB). Verified live by a read-only script instead. Follow-up #1659.

### 🔵 Nits / suggestions (Minor)
Fixed in 9f40592b:
- `NULLS FIRST` on descending sorts and a non-unique tie-break could repeat or skip rows across pages (now
  `NULLS LAST` for DESC plus `entity, geoid, jurisdiction_id`).
- `%` and `_` in the search acted as wildcards (now escaped; test added).
- Offset was not in the URL and reset one render late (now `?offset=`, reset on filter/sort change).
- Unknown `cohort` / `sort` in the URL showed a wrong label or a 422 (now fall back); search box re-syncs on back.
- Duplicate React row keys when two jurisdictions share a geoid (now include `jurisdiction_id`).

Left as is:
- A `?state=` outside the report's state list still lists that state's misses although the dashboard has no badge
  for it. Harmless; the title states the scope actually queried.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1592 (four parts); dated implementation note added for the extra `site_error` status |
| Conventional Commits | ✅ | co-author trailers present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | API-layer module only; nothing in `scripts/` |
| dbt for transformations | ✅ | read-only reporting query in the batch-jobs API, same pattern as `pipeline_stage_report` |
| Naming | ✅ | `state_code`, `website_url` |
| Scope label matches filter | ✅ | cohort and state ride in the URL; title names them; unknown values fall back |
| Docs | ✅ | `batch-failure-reasons.md` section added |
| Telemetry and logging | ✅ | route logs failures; follows the existing batch-jobs routes |
| Tests | ✅ (partial) | validation, SQL shape, missing-column and escape tests; warehouse invariant → #1659 |

## Test Coverage
Local: `pytest tests/test_discover_misses_1592.py` 8 passed, 3 skipped (warehouse); related `-k "discover or batch_job"`
113 passed; ruff clean on new files; `tsc --noEmit` and eslint clean. Read-only live check on the local warehouse:
totals equal the badge for three cohorts and sampled states; `q=%` returns 0 (literal), descending candidate sort works.

## Verdict
**approve-with-nits.** Nothing blocking. Merge once required CI is green on the head commit.
