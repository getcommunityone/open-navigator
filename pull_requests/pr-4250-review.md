---
pr: 4250
branch: fix/4151-drop-county-query
title: "fix(places): stop showing a county filter the list does not apply"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
head_sha: 16ade658e5f86dabed5c76f5c67ced17b56fe001
verdict: approve
---

# PR Review: fix(places): stop showing a county filter the list does not apply

## Summary

The Places page read `?county=`, showed a County chip, and sent `county` to search. Search ignores that name, so the chip described a narrower list than the one on screen. This PR drops that filter. A county government is still a level (`levels=county`), and a special-district list still uses `district_county`. The issue's contract allows this drop. Verdict: approve.

## Scope of Change

- Files changed: 6 (+16 / -29)
- Areas touched: web_app, web_docs
- Commits: `16ade658e` fix(places): stop showing a county filter the list does not apply
- Range reviewed: `5380ed9e2a188574dcdae190fd0378fe890d3cc4..16ade658e5f86dabed5c76f5c67ced17b56fe001`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | not reported yet on `16ade658e` |
| Documentation Build | not reported yet on `16ade658e` |
| Backend Tests | not reported yet on `16ade658e` |
| API Types | not reported yet on `16ade658e` |
| PR conventions | not reported yet on `16ade658e` |

Merge waits until the required checks are green on the latest commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No new numbers.
- Personal data: clean.
- Destructive or bulky data changes: clean.

## Strengths

- The chip, the query parameter, and the URL reader go together, so the label cannot claim a county the list does not use.
- `district_county` is untouched. Its tests still name the county from the matched districts.
- A test checks that `?county=Tuscaloosa` is dropped on the way back to the URL and does not count as a filter.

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
| Issue first | Yes | Branch `fix/4151-drop-county-query`. PR says `Closes #4151`. Four parts present. Story: MAP-3.2. The drop is the contract's second choice, dated on the issue. |
| Conventional Commits | Yes | `fix(places): stop showing a county filter the list does not apply` |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | No Python change |
| dbt for transformations | Yes | Not touched |
| Naming | Yes | |
| Keys | Yes | |
| Calendar years | Yes | |
| Scope label matches filter | Yes | The false county chip is removed |
| Match evidence on filtered tiles | Yes | Not touched |
| Docs | Yes | `web_docs/docs/development/search-places-handoff.md` |
| Telemetry and logging | Yes | |
| Tests | Yes | `placesFilters.test.ts` plus the two Places page tests |
| Shared libraries | Yes | Frontend only |

## Test Coverage

`npx vitest run src/lib/placesFilters.test.ts src/pages/JurisdictionsSearchDistrictCounty.test.tsx src/pages/JurisdictionsSearchFilters.test.tsx` — 13 passed. The page was not opened in a browser. The chip only appeared for a hand-typed address, and the unit test covers that address.

## Verdict

approve. Merge after the required checks are green and the branch has no conflict with main.
