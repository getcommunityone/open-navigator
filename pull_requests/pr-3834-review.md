---
pr: 3834
branch: feat/1292-overview-tile-drills
title: "feat(stories): open the Overview's agendas, jobs claims, sites and projects counts"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: frontend-specialist (read-only) + cloud worker 5
verdict: approve-with-nits
---

# PR Review: feat(stories): open the Overview's agendas, jobs claims, sites and projects counts

## Summary
Second slice of #1292 (Refs). The Overview's `StatRow` turns four counts (agendas, jobs claims, sites, projects) into `DrillValue` buttons that open `KpiDrillSheet` lists, paged on the `offset`/`total` from #3824. The agendas and claims tiles now read the endpoint's `total`, so tile and list agree. Meetings and passages stay plain until their per-meeting list exists. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: web_app (api client, stance components, story utils, tests), web_docs
- Range reviewed: `origin/main...feat/1292-overview-tile-drills`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks (no backend change) |
| API Types | see PR checks (no type change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none in served paths. Test rows live only in `*.test.tsx`. A missing table (`total: null`) renders "not loaded", never 0; 0 tiles are not drillable.
- Personal data: claim speakers are shown as served (`speaker_name`, "First L." unless an official, redacted by the API). No client-side inference.
- Destructive data changes: none.

## Tile equals list (verified)
- agendas: tile = `total` (`when=all`, undated included); the drill sends the same state/city.
- claims: tile = `total` (falls back to the phase sum); same `_scope_where`.
- sites: tile = sum of every status = `sites_total(rows, None)`; the drill drops city, as the tile's fetch does, and its label names the state.
- projects: tile and drill both read `total` with state/city.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None open. Fixed in this PR after review: outside links (`document_url`, `source_url`) render as links only when http(s); the sites list's label never names a city, since its fetch never sends one.

### Nits
- `storyDrill.ts`: `available: total != null` can't flag a missing projects table, because `/projects` defaults `total` to 0. Not visible today: a 0 tile isn't drillable.
- `StatRow.tsx`: the sheet title is derived from the tile label by regex. An explicit short title per kind would be sturdier.
- No test pages past 25 rows for the new kinds. The paging logic is shared with the existing kinds, which are covered.

## Local checks
- `npx vitest run src/components/stance src/utils src/pages`: 238 files, 1962 tests passed.
- `npx tsc --noEmit`, eslint on touched files: clean (no new warnings).
