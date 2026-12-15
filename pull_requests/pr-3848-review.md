---
pr: 3848
branch: feat/3470-where-the-money-goes
title: "feat(web_app): plain 'Where the money goes' table beside the Money game"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (frontend-specialist read-only pass, findings verified against the code)
verdict: approve
---

# PR Review: feat(web_app): plain 'Where the money goes' table beside the Money game

## Summary

Refs #3470, first slice. The PR adds a plain table of a place's real `/api/local-finance` spending areas under the
Money game card. It also adds a vitest file and the governed page `web_docs/docs/development/local-finance.md`. There
is no API, dbt or data change, and it isn't an owner-only merge.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Every row is an API category. A missing share shows "—". With no categories, the table
  shows an explicit empty state and no rows, and drops the total line when `direct_expenditure` is null. The test
  fixtures are named as test-only and stay in the test file.
- **Personal data:** none. The data is government finance only.
- **Destructive changes:** none.

## Findings

The read-only pass found one should-fix item, which is fixed in this PR and tested:

1. The fallback note covered only the state fallback (`!matched && level === 'state'`). It missed two cases: a city
   request answered by its county (`matched` true, `level` county), and the API's last resort when there is no state
   row (the state's largest government). Now any answer for another government than the one asked for says which
   government it shows: "so these are statewide" or "so these are for Sample County". Two new tests cover this.

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- Amounts of 999.95M or more printed as "$1000.0M". The unit is now picked after rounding (fixed, tested).
- The table appears only once loaded and is hidden on a 404, so the content below shifts a little when it arrives.
  Nothing is faked while it loads.
- The table's `h3` sits under the section's `h2` heading, which is fine for heading order.
- Outside this PR: the `/api/local-finance` city lookup uses a prefix `ILIKE` ("Columbia" could match "Columbia
  Heights"). The note above would name the government shown, but the resolver itself is the API's existing behaviour.

## Checks
- `npx vitest run src/components/WhereTheMoneyGoes.test.tsx`: 7 passed.
- `npx tsc --noEmit` is clean, and eslint is clean on the touched files.
- Not run: a browser check at 375px. The table is three columns and long area names wrap.
