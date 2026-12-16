---
pr: 3793
branch: fix/3765-health-center-state-shade
title: "fix(web_app): shade US states on health-center locations national map (#3765)"
author: cursor-agent
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent
verdict: approve-with-nits
---

# PR Review: fix(web_app): shade US states on health-center locations national map (#3765)

## Summary

Adds flat neutral-grey state polygon fills under the cluster bubbles on the Access to health care story's
"Health center locations" national map, matching the data-center locations map which uses the same
`HOUSE_THEME.neutral` (#D3D9DB) colour. The national map now renders a `StateShapes` Leaflet layer
(us-atlas@3 WGS-84 TopoJSON) instead of an OpenStreetMap tile basemap; state-level views keep the tile
basemap for street context. The ChartFrame legend gains a "State" entry for the national view so every
drawn colour is named. TypeScript compiles clean; the data-center map is untouched.
Verdict: approve-with-nits.

## Scope of Change

- Files changed: 2 (+78 / -5, excluding generated files)
- Areas touched: web_app
- Commits:
  - `0653320b3 fix(web_app): shade US states on health-center locations national map (#3765)`
  - `eaa8b82bc Merge remote-tracking branch 'origin/main' into fix/3765-health-center-state-shade`
  - `247eb6c6d Merge remote-tracking branch 'origin/main' into fix/3765-health-center-state-shade`
- Range reviewed: `02b73ebd079fe33c27d3ce32d93256d2db44ac4b..247eb6c6dd41b07e84606d3ab3593aa1db063236`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | 🟡 Queued at review time |
| Documentation Build (Docusaurus) | 🟡 Queued at review time |
| Backend Tests (Python) | 🟡 Queued at review time |
| API Types (OpenAPI → TypeScript) | 🟡 Queued at review time |
| PR conventions | 🟡 Queued at review time |
| TypeScript (`tsc --noEmit`) | ✅ Clean locally (160s run, exit 0) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** Clean. No API keys, tokens, credentials, or `.env` content introduced.
- **Fabricated data:** Clean. All site counts come from the HRSA API via real data; no hardcoded numbers appear in a served path.
- **Personal data:** Clean. No personal data stored, logged, or exposed.
- **Destructive/bulky data changes:** Clean. No `data/cache/` touched, no large binaries, no warehouse tables outside dbt.

## Strengths

- `STATE_SHAPES_FILL = '#D3D9DB'` hardcodes the hex value that `HOUSE_THEME.neutral` returns for the default
  theme, and the legend sources its value from `HOUSE_THEME.neutral` — the two are identical for the default
  theme and the constant makes the fill value explicit in the map layer.
- Rendering `StateShapes` only when `stateCode === null` preserves the street-tile basemap for state-level
  drills where street context is valuable.
- `interactive: false` on the GeoJSON layer correctly allows clicks to pass through to cluster markers.
- The layer removes itself on unmount (cleanup return in `useEffect`) — no memory leak.
- The legend's `STATE_SHAPE_KEY` is prepended to `HEALTH_KEY` only at national scope, so state-level views
  don't show a legend item that has nothing drawn.
- `topojson-client` is already a declared dependency — no new package added.
- `staleTime: 60 * 60_000` caches the TopoJSON for one hour, avoiding repeated 100 KB CDN fetches on zoom.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`HealthClusterMap.tsx:22` — `STATE_SHAPES_FILL` could reference `HOUSE_THEME.neutral` directly** to
   keep the two values guaranteed in sync across themes. As written, a theme change that makes
   `HOUSE_THEME.neutral` differ from `'#D3D9DB'` would cause the legend to show a different swatch than
   the map draws.
   ```ts
   // current
   const STATE_SHAPES_FILL = '#D3D9DB'
   // suggested
   import { HOUSE_THEME } from '../../utils/houseTheme'
   const STATE_SHAPES_FILL = HOUSE_THEME.neutral
   ```
   Low risk in practice since the default theme is stable, but worth aligning.

2. **`healthLayer.test.tsx` — no test for the national legend update** The test at line 44 asserts
   `HEALTH_KEY.every((k) => k.color === HEALTH_COLOR)` but does not cover the new dynamic legend
   returned when `stateCode === null`. A one-line assertion confirming `STATE_SHAPE_KEY` appears at
   index 0 when `stateCode` is omitted would prevent silent regression.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/3765-health-center-state-shade`, PR says `Closes #3765`, issue #3765 has all four sections |
| Conventional Commits | ✅ | `fix(web_app): shade US states on health-center locations national map (#3765)` |
| No fabricated data | ✅ | Clean scan |
| New Python in `packages/` | ✅ | No Python changed |
| dbt for transformations | ✅ | No SQL/dbt changed |
| Naming | ✅ | No new API columns or model names |
| Keys | ✅ | No schema/model changes |
| Calendar years | ✅ | Not applicable |
| Scope label matches filter | ✅ | `scopeLabel` passed through; no URL-param change |
| Match evidence on filtered tiles | ✅ | Not applicable (map layer only) |
| Docs | ✅ | No new docs required; behavioural fix only |
| Telemetry and logging | ✅ | Not applicable (frontend visual only) |
| Tests | 🔵 | Existing test covers legend export but not the new dynamic national legend; see nit #2 |
| Shared libraries | ✅ | No `packages/` changes |

## Test Coverage

Existing: `healthLayer.test.tsx` covers `HEALTH_KEY` colour, legend keys, frame title, HRSA credit.
Not covered: the dynamic `legend` array when `stateCode === null` (nit #2). The `StateShapes` Leaflet
component is not unit-tested (acceptable — it is a Leaflet side-effect component with no testable return value).
Locally run: `npx tsc` (exit 0).

## Verdict

approve-with-nits — no blocking findings. Nit #1 (derive fill colour from `HOUSE_THEME.neutral`) and
nit #2 (national-legend test) are low-risk and can be followed up under issue #3765 or a small action item.
The core behaviour is correct: grey state fills, counts on top, legend complete, data-center map unchanged.
