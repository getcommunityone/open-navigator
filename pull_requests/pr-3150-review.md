---
pr: 3150
branch: feat/2812-street-label-collisions
title: "feat(map): keep data center names from overlapping on the street drill (#2812)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: feat(map): keep data center names from overlapping on the street drill (#2812)

## Summary

On the street drill, a site name that would overlap a higher-ranked one is hidden, and its pin stays.
- **The rule:** a pure, tested `labelsToKeep` (greedy, sorted by `labelPriority`, ties broken by id).
- **Measuring:** an effect in `SiteStreetMap.tsx` measures the drawn tooltips after zoom, pan and layer changes
  (debounced 60 ms) and marks the losers with `site-name-collide` (opacity 0, so they can be measured again).

## Scope of Change

5 files: `siteStreet.ts`, `SiteStreetMap.tsx`, `index.css`, `siteStreet.test.ts` (5 new tests), and
`web_docs/docs/guides/data-stories.md`.

## CI Status

Required checks were running at review time; merge waits for them. Agent run: vitest `src/components/stance` 449 of
449 passed, and `tsc --noEmit` is clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none.
- Personal data: none.
- Destructive data changes: none.

## Verification

- The effect clears the class before it measures, so a name comes back when a zoom gives it room.
- Names hidden by the labels-off rule (`display: none`) measure 0 wide and are skipped.
- Tooltips are not interactive, so an opacity-0 name never blocks a click on the map.
- The effect cleans up its listeners and timer.
- Pin colours, shapes and the legend are untouched (#3108).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. Nobody has checked the Ashburn, VA view at zoom 15–16 in a browser. The rule is unit-tested, and the measuring code is
   simple, but the issue's first check ("no two visible names overlap") needs a look after merge.
2. The rule also applies from zoom 13, where names first show, not only from 15. It's the same tooltip mechanism, so
   this is consistent.
3. `layeradd` and `layerremove` fire for every marker as clusters change. The 60 ms debounce collapses them into one
   measure.

## Verdict

**approve-with-nits**
