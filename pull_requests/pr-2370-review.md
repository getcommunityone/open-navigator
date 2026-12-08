---
pr: 2370
issue: 2337
branch: fix/2337-place-resets-map-drill
title: "fix(home): any place or level change resets the map's own drill (map_state)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review)
verdict: approve
---

# PR Review: fix(home): any place or level change resets the map's own drill (map_state)

## Summary

The map keeps its own drill in `?map_state=XX` (#2304). #2335 cleared it when the story pages' place changed. This PR
clears it on every other place or level change: the header and home picks, National (header, phone toggle, home level
menu, the title's "The United States") and `/stories`. So the map always follows the place chosen.

## Scope of Change

- `web_app/src/utils/headerPlace.ts`: `searchAfterPick`, `searchForNational` (only where it returns a change) and
  `searchForScope` drop `map_state`.
- `web_app/src/pages/HomeV9.tsx`: `setUrlNational`. `web_app/src/pages/DataStories.tsx`: `applyPlace`.
- New `web_app/src/utils/placeResetsMapDrill.test.ts`; a docs line in `development/data-center-meeting-lean.md`.

## Rubric

- **Issue first / branch / PR body:** #2337 has all four parts; the branch and `Closes #2337` match.
- **Docs with the change:** the map drill decision section lists every path that clears `map_state`.
- **Behaviour kept:** `searchForNational` still returns `null` when there is nothing to change, so a click that changes
  nothing doesn't navigate. `mapDrill.ts` has no imports, so the new import from `headerPlace.ts` can't create a cycle.
- **No fabricated data / privacy / secrets:** none added; there are no data or API changes.
- **Tests:** the 4 new tests fail on `main` and pass here. Full vitest: 223 files and 1,838 tests pass. `tsc` is clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The home and `/stories` setters are checked by reading the source, because vitest here has no DOM. The live path belongs
  to `e2e/map-taps.check.mjs` (#2336).

## Verdict

**approve**
