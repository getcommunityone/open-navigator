---
pr: 5124
branch: fix/5123-search-clutter-and-mobile-tabs
title: "fix(search): remove duplicate place chips, Datamuse junk, Ask meetings link, and add mobile tab scroll cues"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: frontend-specialist subagent (read-only) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(search): remove duplicate place chips, Datamuse junk, Ask meetings link, and add mobile tab scroll cues

## Summary
The PR clears clutter off `/search`. The state and city chips go, and so does their count in the Filters badge, because
the header place toggle already names the town. It also removes the off-topic Datamuse "Related searches" strip and the
unclear "Ask meetings" link, and gives the phone result-type tabs the same scroll fade and arrows as a town's tabs. On a
phone this puts results higher on the first screen, and nothing the owner decided is undone.

As first pushed, the PR had one blocking gap: with results on screen, a reader had no way to widen Tuscaloosa to all of
Alabama. The PR also said the place could be changed in the Filters drawer, but the drawer had no city control. The
reviewer fixed this on the branch, with a test. With the fix in, the verdict is approve-with-nits.

## Scope of Change
- Files changed: 8 (+262 / -121, excluding this review file), after the reviewer's fix
- Areas touched: web_app, web_docs
- Commits:
  - 58c5c973b fix(search): remove duplicate place chips, Datamuse strip, Ask meetings link, and add mobile tab scroll cues
  - 64314f48b docs(pr-5124): auto-write rubric review [skip review]
  - (reviewer) fix(search): let the Filters drawer widen a city search to its state
- Range reviewed: `9ce5b7274..64314f48b`, plus the reviewer's fix commit

## CI Status
Read on 64314f48b, before the reviewer's fix commit, which starts a new run.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review time |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | skipped (no Python changed) |
| API Types (OpenAPI -> TypeScript) | pending at review time |
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| CodeQL | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The counts in the new component's test are test-only. The served code
  formats real `tabCounts`.
- **Personal data:** clean. Nothing new is stored or logged.
- **Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean. The new wording is navigation only.
- **Destructive or bulky data changes:** clean.

## Strengths
- Real decluttering. The town appeared three times and now appears once in the header and once in the results summary.
- The summary line "in Tuscaloosa, AL" / "in Alabama" replaces the terse "· State: AL · City: Tuscaloosa".
- `SearchResultTabsMobile` reuses `useScrollEdges` and the existing `index.css` fade rule, matching `TownLayout.tsx`
  (#4568), so phone readers can see there are more result types.
- Chat stays reachable: the footer's "Chat & Contact" link (target sitemap decision E) and `NothingFound`'s "Ask a
  question about meetings".
- The header place control on `/search` reads `?state=&city=` from the URL first (`headerPlaceState` and
  `phonePlaceState` in `utils/headerPlace.ts`), so the label still matches the filter.

## Findings
### 🔴 Blocking (Critical)
- **Fixed on the branch.** `web_app/src/pages/UnifiedSearch.tsx` (chip list near line 1112, drawer near line 2516): a
  city search could not be widened to its state while results were on screen.
  - Before this PR, the "Tuscaloosa ×" chip called `removeCity`. After it, `removeCity` was reachable only from
    `NothingFound`, which shows only when every tab is empty.
  - The Filters drawer has only a State select, and picking the state already selected does nothing. The header toggle
    switches only between the saved town and National.
  - So `/search?q=housing&state=AL&city=Tuscaloosa` with 58 results offered no way to get to all of Alabama. That breaks
    `web_app/CLAUDE.md`, "broaden up the hierarchy (city → state → national) without losing context", and the issue's
    own "editable inside the Filters drawer".
  - The subagent and the coordinator each traced this in the code.
  - Fix: a City row in the Filters drawer (`data-testid="search-city-filter"`) names the city and has a **Search all of
    Alabama** button that calls `removeCity`.
  - New test: "still lets the reader widen the city to the whole state from the Filters drawer (#5123)" in
    `UnifiedSearchStateFilter.test.tsx`. It fails without the fix.
  - `site-navigation.md` now describes the drawer correctly.

### 🟡 Should fix (Important, non-blocking)
- None remaining.

### 🔵 Nits / suggestions (Minor)
- `UnifiedSearch.tsx`, results summary line: with county widening on (`county_fips`), it still says "in Tuscaloosa, AL"
  although the results cover the county. The county chip does say "Tuscaloosa and all of Tuscaloosa County", and the old
  "· City: Tuscaloosa" label had the same gap. It mixes "Tuscaloosa, AL" with "Alabama", and it shows only when the tab
  has results.
- The chips row's **Clear all** now keeps the place (`clearNonPlaceFilters`). The drawer's **Clear all filters** still
  clears it (`clearAllFilters`). The two are close in name and differ in what they do.
- `SearchResultTabsMobile.tsx`: a chevron button unmounts when its end is reached, so a keyboard user loses focus. The
  component's own `scrollEdges` effect repeats the work of `useScrollEdges`. Both are harmless.
- The new component's test checks the markup and the CSS rule only. It doesn't check that the chevrons appear on
  overflow or that `onSelect` fires.
- `GET /api/search/related` (Datamuse) has no caller in the UI any more. `citations.md` says so. Remove it in a backend
  pass if it stays unused.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/5123-…`, `Closes #5123`. The issue has all four parts, `Story: CORE-4.2` and a Jira line |
| Conventional Commits | Yes | Every commit |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes, after the fix | The header and summary name the URL's place. The city → state widening is restored in the drawer |
| Match evidence on filtered tiles | n/a | Tiles unchanged |
| Docs | Yes | `site-navigation.md`, `citations.md`, `site-look-and-navigation.md` updated in the same PR |
| Telemetry and logging | n/a | |
| Tests | Yes | Regression tests for chips, badge, removed strip and link, the mobile strip, and city widening |
| Shared libraries | n/a | |
| Owner's navigation decisions (target sitemap A–G, `top-navigation-decision.md`) | Yes | Top nav untouched. Chat link moves off the page in line with E. Nothing in A–G undone |

## Test Coverage
Run locally in the PR worktree (`~/projects/on-5123`):
- `npx vitest run src/pages/UnifiedSearchStateFilter.test.tsx src/pages/UnifiedSearch.disputed.test.tsx src/pages/UnifiedSearch.legislation.test.tsx src/components/search/ src/hooks/useScrollEdges.test.tsx src/components/HeaderPlaceScope.test.tsx`:
  10 files, 42 tests, all passed (before the fix).
- After the fix, `UnifiedSearchStateFilter.test.tsx`: 11 of 11 passed.
- `npx tsc --noEmit`: exit 0, before and after the fix.
- `npx eslint` on the changed files: 4 `no-explicit-any` errors in `UnifiedSearch.tsx`. `main` has the same 4, so none
  are new.

## Verdict
**approve-with-nits.** The one blocking gap, widening a city search to its state, is fixed on the branch with a test.
The nits are for a later pass. Merge once the required checks are green on the latest commit.
