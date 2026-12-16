---
pr: 3910
branch: feat/3470-local-finance-year
title: "feat(api): optional fiscal year parameter on /api/local-finance"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, each point traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(api): optional fiscal year parameter on /api/local-finance

## Summary
The PR adds an optional `year` query parameter to `GET /api/local-finance` (one slice of #3470). Every SQL step of the
cascade gains `($n::int IS NULL OR fiscal_year = $n::int)`, so a call without `year` binds NULL and behaves as before.
An asked year with no row anywhere is a 404 naming the year, and a malformed year is a 400 before any query, so no
other year's dollars are ever shown under the asked one. `/combined` binds NULL and is unchanged. Tests cover each
path with a fake pool. Verdict **approve-with-nits**.

## Scope of Change
- Files changed: 3 (+276 / -21)
- Areas touched: api / web_docs / tests
- Commits:
  - `346c05b1` feat(api): optional fiscal year parameter on /api/local-finance
- Range reviewed: `f9804fab..346c05b1`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | running at review time |
| Documentation Build | queued at review time |
| Backend Tests | queued at review time |
| API Types | queued at review time |

Merge waits for all four to be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The only dollar figures are test fixture rows inside
  `tests/test_api_local_finance_year_3470.py`; the route serves warehouse rows only and 404s on a missing year.
- Personal data: clean (government finance only).
- Destructive or bulky data changes: clean.

## Strengths
- Backward compatible by construction: NULL year leaves every query's result unchanged.
- Refuses to swap years silently, in line with "No Fabricated Data".
- The response cache keys on the full query string (`core_lib.http.response_cache`), so `year=2023` and the latest
  year never share a cached body.
- Year arrives as a string (wire rule) and is bound as an integer (storage rule).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/local_finance.py`: the file already had ruff UP/format drift before this PR (`Optional`, `List`, long
  lines). Left alone to keep the diff small; a later touch could run `ruff format` on the whole file.
- The forced `level=state` path still falls back to the largest government in the state (the DC rule) when no state
  row exists for the year. That is existing behaviour, now limited to the asked year and pinned by
  `test_any_government_fallback_stays_in_the_year`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3470-…`, `Refs #3470` (one slice; the issue stays open) |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | missing year → 404 |
| New Python in `packages/` | n/a | route change only |
| dbt for transformations | ✅ | only a WHERE filter on a served mart |
| Calendar years | ✅ | string on the wire, integer in SQL |
| Docs | ✅ | `web_docs/docs/development/local-finance.md` updated |
| Telemetry and logging | ✅ | `local_finance.requested_year` span attribute |
| Tests | ✅ | 11 new tests that fail without the change |

## Test Coverage
`pytest tests/test_api_local_finance_year_3470.py tests/test_api_property_tax_rate_income.py`: 14 passed locally.
Covered: latest year when omitted (NULL bound), asked year, cascade stays in the year, 404 with no row, forced level
404, any-government fallback in the year, four malformed years → 400 with no query, `/combined` binds NULL. Not run:
a live warehouse query (no database in this cloud session).

## Verdict
approve-with-nits. Merge once the four required checks are green.
