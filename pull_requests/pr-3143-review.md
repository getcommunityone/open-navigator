---
pr: 3143
branch: fix/3079-drop-sided-kpi
title: "fix(home): drop the public-side number from the drilled map's KPI strip (#3079)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
head_sha: 6d8d6e08b
verdict: approve-with-nits
---

# PR Review: fix(home): drop the public-side number from the drilled map's KPI strip (#3079)

## Summary

The strip over a drilled state no longer shows the third number built from the retired public and officials readings
(#3043, #3044). The strip keeps the state's and the county's meeting counts. The code that existed only to feed that
number is removed: `sidedKpiFor`, `sidedKpiLabel`, the `sided` field on `MapKpis`, and the two per-side
`statePlacesQuery` calls (`publicPlaces`, `officialsPlaces`).

## Scope of Change

7 files, +21/-120: `HomeShapeMap.tsx`, `MapMeetingKpis.tsx`, `shapeMeasure.ts`, their tests (`round37.test.tsx`,
`MapMeetingKpis.test.tsx`, `shapeMeasure.test.ts`), and `web_docs/docs/development/site-look-and-navigation.md`.

## CI Status

Required checks were running at the time of review; merge waits for them. Agent run: vitest `src/components/home` 254
passed and 0 failed, and `tsc --noEmit` is clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. The change only removes a displayed number.
- Personal data: none.
- Destructive data changes: none (UI only).

## Verification

- The deleted `publicPlaces` and `officialsPlaces` queries were read only by `sidedKpi`. A grep on the branch finds no
  other use. The hover callout reads `infoFor(shown)` (`HomeShapeMap.tsx:493`), not those queries, so it is
  unaffected. The page also makes two fewer requests per drilled state.
- The numbers card and its KPI rows (AGENTS.md, #2630) are untouched: only the strip's optional third cell went.
- The docs page is updated in the same PR, as AGENTS.md requires.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `kpiPlaceName` (`MapMeetingKpis.tsx:39`) is now used only by its own test. It can go in a later cleanup.
2. The left-panel column keeps `grid-cols-3` with two cells. That matches how it already looked whenever the third
   number was null (an empty placeholder), so nothing moves. A later polish could make it `grid-cols-2`.

## Verdict

**approve-with-nits**
