---
pr: 4260
branch: feat/4138-three-doors
title: "feat(web_app): open Your Town, Data Stories and Search from the header, and make home find your town"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (Claude Opus 5.5)
head_sha: bab01d4118a93bd492a52e043d2e23dcd8c39688
verdict: approve-with-nits
---

# PR Review: feat(web_app): open Your Town, Data Stories and Search from the header, and make home find your town

## Summary

The header's three links now open pages instead of scrolling home, phones get a bar with the same links plus Home, and home
starts with what the site is for and a box to find your town, or with the saved town's news. HomeV9 loses about 1,400 lines;
the lists it held moved to `/search`, `/about#impact` and `/how-it-works`, and the old anchors redirect. It works at every
width checked. Nothing blocking. The reviewer also wrote the change, so this is not an independent review.

## What was checked

- **Scans:** no secrets, no made-up figures, no destructive change. Every figure on home comes from the same endpoints as before.
- **Privacy:** the typed text goes to the geocoder once, on submit only. Analytics records city, county or state, not the
  text. Only the town is saved (`savedPlace`, #4258).
- **Scope label matches filter:** `homeTown` takes the address's place, then the saved one. National, a whole state or a
  drilled map never name a town. Covered by tests.
- **Home numbers card:** kept, with all its rows (AGENTS.md, #2630).
- **Old links:** `/#search`, `/#how-it-works`, `/#impact` and `/#data-stories` opened in a browser and landed correctly.
- **Phone bar:** hidden where a story has its own bar. The map sheet and the page's Close sit above it.
- **Tests:** 3,404 web tests and the type check passed before the last wording and search-box edits; the 37 tests for the
  touched files and the type check passed after them. Three browser checks pass on the production build.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

- **A ZIP can't name its city yet.** 35405 is partly in Tuscaloosa, but home can only offer its county. The page says so
  and asks for the city. The fix is the ZIP-to-town table, #2927, which is next.

### 🔵 Nits

- Three browser-check expectations were changed because the design changed, not to hide a failure: the topic row on a
  phone's home, the header's search icon, and a story's state, which is now in the path.
- `TownFrontPage` is now in the home bundle, because home shows its Top stories. The build warns about it. The returning
  reader's stories appeared in about 4 seconds on a busy machine, against 18 when it loaded separately on the dev server.
- The lint errors in `UnifiedSearch.tsx` and `CensusDrilldownMapPage.tsx` were there before this change.
