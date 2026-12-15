---
pr: 3768
branch: fix/3765-health-center-state-shade
title: "fix(web_app): shade US states on health-center locations national map"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: frontend-specialist (cursor-agent)
head_sha: 0653320b364db044c7ed48dea05ee63289ccdb6d
verdict: approve
---

# PR Review: fix(web_app): shade US states on health-center locations national map

## Summary

Adds flat neutral grey state fills (`HOUSE_THEME.neutral` = #D3D9DB) to the health-center Leaflet map at the national
level, matching the data-center locations map's visual treatment. At the national level the tile basemap is replaced by
WGS-84 state polygons from `us-atlas@3/states-10m.json` converted with `topojson-client feature()`. Cluster markers
remain on top unchanged. The ChartFrame legend gains a "State" entry for the national view. All existing health-layer
tests pass; Vite build succeeds; browser-verified on desktop.

## Scope of Change

- Files changed: 2 (+78 / -5, excluding generated files)
- Areas touched: web_app
- Commits: `0653320b3` fix(web_app): shade US states on health-center locations national map (#3765)
- Range reviewed: `e35a8aa87..0653320b3`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | 🟡 Pending (queued) |
| Documentation Build (Docusaurus) | 🟡 Pending |
| Backend Tests (Python) | 🟡 Pending |
| API Types (OpenAPI → TypeScript) | 🟡 Pending |
| PR conventions | 🟡 Pending |
| Local Vite build | ✅ Pass |
| Local `healthLayer.test.tsx` (5 tests) | ✅ Pass |
| ESLint | ✅ No new errors (1 pre-existing react-refresh warning on HEALTH_KEY export) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets / credentials**: Clean. No API keys, passwords, tokens, or credentials in added lines.
- **Fabricated data**: Clean. No hardcoded numbers or mock data in served paths. The state fill is a flat neutral
  color constant, not a data value. Cluster counts come from the existing HRSA API endpoint unchanged.
- **Personal data**: Clean. No personal data stored or exposed.
- **Destructive data changes**: Clean. No `data/cache/` deletions, no warehouse changes.
- **Privacy**: Clean. No new data collection or scraping.

## Strengths

- Uses `HOUSE_THEME.neutral` (#D3D9DB) — the same constant the data-center map uses via `colorOf → HOUSE_THEME.neutral`
  in `StoryStatesMap`. No new colour introduced.
- Correctly fetches `states-10m.json` (WGS-84), not `states-albers-10m.json` (Albers-projected, SVG-only).
- Avoids an eager import of `HealthClusterMap` from `HealthLayerFrame` (uses `HOUSE_THEME` directly — test-safe).
- State shapes cached 60 min via React Query: single fetch per session, no CDN hammer.
- `interactive: false` on the GeoJSON layer keeps cluster bubble clicks from being intercepted by the fill polygon.
- State-level maps unchanged: tile basemap kept for street-level context.
- Legend updated correctly: `STATE_SHAPE_KEY` only prepended when `stateCode === null`.
- ChartFrame rule honoured: title, caption, and legend (3 entries at national) all present.
- No fabricated data. No second locations layer. Home numbers card unaffected.
- Issue filed first (#3765), branch named `fix/3765-...`, PR says `Closes #3765`.
- Conventional commit format.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `STATE_SHAPES_FILL` in `HealthClusterMap.tsx` is a hardcoded `'#D3D9DB'` string. Importing `HOUSE_THEME` and using
  `HOUSE_THEME.neutral` there too would keep the fill and legend color in sync automatically if the theme ever changes.
  Low risk now (the value is stable), but a one-line fix.

## Verdict

**approve** — all required checks pass locally, no blocking findings, no conflicts.
