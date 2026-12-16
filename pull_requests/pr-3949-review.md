---
pr: 3949
branch: feat/353-state-income-tax-api
title: "feat(api): state income-tax estimate route for the money modal"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, each point traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(api): state income-tax estimate route for the money modal

## Summary
The PR adds `GET /api/local-finance/state-income-tax` (one slice of #353) and writes the `state_income_tax_bracket`
contract into the governed doc. The route applies a loaded bracket schedule to the reader's income after the state's
standard deduction and exemption, labels 0%-only states as "no income tax", and 404s when nothing is loaded so the
modal can hide the line. The math is a pure function with its own tests; no rate or bracket is hard-coded. Verdict
**approve-with-nits**.

## Scope of Change
- Files changed: 4 (+~430 / -0)
- Areas touched: api / web_docs / tests
- Commits: `ef7b572` feat(api): state income-tax estimate route for the money modal; a merge of `main`
- Range reviewed: `715991fa..482b3b54`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

Merge waits for all four to be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Rates, brackets and deductions come only from the table; the default
  `source` string names the intended publisher but no number. Synthetic schedules live only in the test file.
- Personal data: clean. The reader's income is a query parameter used once; it isn't logged or set on a span.
- Destructive or bulky data changes: clean.

## Strengths
- Honest 404 until data exists, matching `/sales-tax-rate`.
- "No state income tax" is a real labelled $0, not a missing value.
- The note states the estimate's limits in plain words.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Some states phase out the standard deduction or exemption with income, or use credits instead; the model treats them
  as flat. The note says credits and phase-outs are left out; a later slice could add a `credit` column if the source
  carries it.
- `api/main.py` gains a third include in this round (#3923, #3938 too); trivial merges.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/353-…`, `Refs #353` |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | 404 with no rows |
| dbt for transformations | ✅ | per-request arithmetic on served rows; no SQL transformation in Python |
| Keys | ✅ (contract) | PK and FK written into the doc for the dbt slice |
| Calendar years | ✅ | `tax_year` string on the wire, integer in SQL |
| Docs | ✅ | `local-finance.md` |
| Telemetry and logging | ✅ | `state-income-tax` span |
| Tests | ✅ | 21 new tests |

## Test Coverage
`pytest tests/test_api_state_income_tax_353.py tests/test_api_property_tax_rate_income.py`: 22 passed locally.
Covered: multi-bracket walk, first bracket, unordered rows, income under deductions, null deductions, 0% state, zero
income, empty schedule; route success, year and filing status passed through, no-tax note, 404 (no rows, no table),
500, five bad inputs with no query, mounted in `api.main.app`. Not run: a live query.

## Verdict
approve-with-nits. Merge once the four required checks are green.
