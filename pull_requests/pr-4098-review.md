---
pr: 4098
branch: feat/2927-district-county-filter
title: "feat(lookup): list a county's special districts from the ZIP lookup"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: Claude Opus 5.5 (the author session, cloud worker 2)
verdict: approve
---

# PR Review: a county's special districts from the ZIP lookup

## Summary
Adds `district_county` to the jurisdictions search (special districts in one county, by mailing address), reads it on
the Places page with a scope headline and a one-click broaden, and links "Special districts in <County> (N)" from the
ZIP lookup. The label and the list use the same rule (`county_jurisdiction_id`), so N matches what the page lists.
Refs #2927: the overlap mart still needs the owner's warehouse.

## Scope of Change
- Areas touched: api (search route, search SQL), web_app (Places page, AddressLookup, zip client, types), web_docs, tests
- Range reviewed: `origin/main..feat/2927-district-county-filter`

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. N comes from the API; the county name comes from matched rows, else "the chosen county";
  the statewide total is hidden under a county filter rather than shown for the wrong scope.
- Personal data: clean. No ZIP or address is sent to the search; only a county id.
- Destructive: clean. Read-only SQL, parameterized (`$n`); every placeholder used (tested).

## Findings
- Blocking: none.
- Should fix: none. Found and fixed in review: with Special Districts plus another level and a county filter, the API
  returns districts only but the page showed the generic "N jurisdictions" headline; `districtsOnly` now includes the
  county filter so the headline names the county.
- Nits: none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Scope label matches the filter | Yes | headline names county and state; "All of <State>" broadens |
| Filter carried in the URL | Yes | `district_county` kept across paging, function and level changes |
| No fabricated data | Yes | see scans |
| Docs with the change | Yes | `zip-lookup-by-boundary.md` |
| API types regenerated | Yes | `api.types.ts` +2 lines |

## Test Coverage
API: SQL shape and placeholders, districts-only, blank filter, echoed county name (6 tests). Web: link label and URL,
API filtering of incomplete counts, the Places headline under the filter (SSR). Full vitest 3224 passed; `tsc` clean.

## Verdict
approve
