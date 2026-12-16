---
pr: 4005
branch: feat/353-state-income-tax-line
title: "feat(money): show the state income tax line in the money modal's bill"
author: claude (cloud worker 6, round 5)
reviewed_at: 2026-12-16
reviewer: claude (self-review against the rubric, findings verified with tests)
verdict: approve-with-nits
---

# PR Review: feat(money): show the state income tax line in the money modal's bill

## Summary
Refs #353. The money modal's bill reads the existing state income-tax route and shows a "State income tax" line when
the route has an estimate, $0 labelled for a no-income-tax state, and nothing on a 404. Requests wait for the income
slider to rest. No number is made up: every figure is the API's, and the line is hidden in production until the
bracket table is loaded. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: web_app (modal, API client, a pure helper, two tests), web_docs
- Range reviewed: `origin/main...feat/353-state-income-tax-line`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none in a served path. The test fixture is in a test file and labelled as one; the modal shows only API figures and hides the line otherwise.
- Personal data: the reader's slider income goes to our own API for one calculation, as the route already documents (never stored or logged).
- Destructive data changes: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- While a new estimate loads, the previous one stays on screen (`placeholderData`) for up to the request time; it then updates. That avoids a flicker but briefly shows the old income's tax.
- No rendered test of the modal itself (the repo's component tests render to static markup, where queries don't resolve); the line logic and the 404 handling are tested directly.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| No fabricated data / explicit empty state | ✅ line hidden on 404, $0 labelled for no-tax states |
| Chart legend names every colour drawn | ✅ the new donut colour is in the legend |
| Docs with the change | ✅ `local-finance.md` |
| Conventional Commit, `Refs #353` | ✅ |

## Test Coverage
`web_app/src/lib/stateIncomeTaxLine.test.ts` (3), `web_app/src/api/stateIncomeTax.test.ts` (3): 6 passed. `tsc --noEmit` clean.

## Verdict
approve-with-nits
