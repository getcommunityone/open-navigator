---
pr: 5080
branch: fix/5079-large-cities-proven-meetings
title: "fix(discover): large cities count as found only with proven recent meetings (#5079)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: coordinator (the authoring session; no separate reviewer)
head_sha: 27e94eae6
verdict: approve-with-nits
---

# PR Review: fix(discover): large cities count as found only with proven recent meetings (#5079)

## Summary
Under the "Cities 100,000+" Filter a city counts as found only when one source shows meetings on 2+ dates in the last
30 days. A channel on file no longer counts. Other Filters keep their rule. The first push broke six database tests,
because the YouTube leg read `published_at` for every Filter; it now runs only under the strict rule.

## Scope of Change
- Areas touched: api / tests / web_docs
- Range reviewed: `origin/main..27e94eae6`

## CI Status
Read on the head commit before merge. The first run failed Backend Tests (six tests in `test_discover_all_gov_types_3072.py`); fixed.

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Read-only queries; counts come from the warehouse.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None open.

### 🔵 Nits / suggestions (Minor)
- The row counts one more missing city than the list behind it (47 and 46). The same gap of one is on main (16 and 15).
- The title rule for loaded videos can count a non-meeting title such as "Meet the Commissioner Session". `int_recorded_meeting` has stricter rules, but needs a dbt build.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #5079, story OPS-2.1 |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | The row and its list read one rule |
| Docs | ✅ | `batch-jobs-discover.md` |
| Tests | ✅ | Unit tests and a database test of the strict rule |

## Test Coverage
Local: the Discover and Batch jobs suites pass, and the eight tests in `test_discover_all_gov_types_3072.py` pass on a
disposable database. Local warehouse, read-only: 271 found under the new rule, 302 under the old one.

## Verdict
approve-with-nits: merge once the required checks are green.
