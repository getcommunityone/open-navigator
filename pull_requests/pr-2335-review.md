---
pr: 2335
issue: 2332
branch: fix/2332-maps-no-story-drill
title: "fix(stories): no map click opens or narrows a story; topic story maps drill in place"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review)
verdict: approve-with-nits
---

# PR Review: fix(stories): no map click opens or narrows a story; topic story maps drill in place

## Summary

Carries out the owner's decision on #1252 (2026-12-07): no story map click opens or narrows a story; the map drills in place
like the Data explorer. #2318 did the home cards and the data center story screens; this PR covers the topic story pages
(`TopicStory.tsx`), town rings on every county map (`StoryCountyMap.tsx`) and the story screen's state picker.

## Scope of Change

- `web_app/src/pages/TopicStory.tsx`: `onMapState={mapDrill.open}` on the national map, the county map follows `map_state`
  with `MapDrillBar` and its story link, and `applyPlace` clears `map_state`.
- `web_app/src/components/stance/StoryCountyMap.tsx`: a ring click calls `clickCounty` (the place list), not `onTown`.
- `web_app/src/components/stance/StoryScreenView.tsx`: a picked state calls `mapDrill.open`.
- `web_app/src/components/stance/mapNoStoryDrill.test.ts`: new (6 tests).
- Docs: `guides/data-stories.md` (dated change note), `development/data-center-meeting-lean.md` (decision section).

## Rubric

- **Issue first / branch / PR body:** #2332 has all four parts; the branch and `Closes #2332` match.
- **Docs with the change:** both governed pages are updated in this PR.
- **UX rules (`web_app/CLAUDE.md`):** the scope label follows the map (`scopeLabel` is the drilled state when `mapOnly`), and
  the story's own label is unchanged. The match evidence (`passages`) is held back on a map-only state, as on the home cards.
- **No fabricated data / privacy / secrets:** none added; there are no data or API changes.
- **Tests:** the new tests fail on `main` and pass here. Full vitest earlier: 218 files and 1,797 tests pass. `tsc` and eslint
  are clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Found and fixed in review: choosing a new story place while the map was drilled elsewhere kept `map_state`, so the map
  stayed on the old state. `applyPlace` in `TopicStory.tsx` and `DataStory.tsx` now clears it, and a test covers both.

### 🔵 Nit (Minor)

- The tests check how the code is wired by reading the source, because vitest here has no DOM. The live tap path belongs to
  `web_app/e2e/map-taps.check.mjs`. That check still expects the old "tap opens the story" and is tracked as #2336.
- The home page's place setter (`HomeV9.tsx` `applyTitlePlace`) and `DataStories.tsx` may keep a stale `map_state` the
  same way. They are a separate path and are tracked as #2337.

## Verdict

**approve-with-nits**
