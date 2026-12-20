---
pr: 4882
issue: 4877
branch: fix/4877-local-finance-city-level
title: "fix(web_app): the money modal never asks for a city's finances on a county page"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: the money modal never asks for a city's finances on a county page

## Summary
Closes #4877. A county page sent `level=city` with no city, and the API correctly answered 400. A small pure helper now gates both level queries in `MoneyGameModal.tsx`. A level the place can't name counts as no data, the same as a 404. Frontend only; there's no API or data change.

## Rubric
- No fabricated data: a level that isn't asked shows the existing no-data state, never a number.
- The scope label is unchanged.
- Docs: `local-finance.md` updated.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The wiring is checked by a test that reads the source text, not a rendered test. It's cheap and catches a revert, but it's brittle to reformatting.
- The issue's second Done-when line ("zero console errors on the page") wasn't re-checked in a browser. Other calls on that page weren't examined.

## Tests
`localFinanceLevel.test.ts` (4 tests; the wiring test fails on main). The full vitest run gives 3,956 passed, and tsc is clean.

## Verdict
approve-with-nits
