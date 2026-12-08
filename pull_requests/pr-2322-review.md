---
pr: 2322
branch: perf/2308-camera-server-clusters
title: "perf(deflock): cluster camera points on the server by viewport and zoom"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: perf(deflock): cluster camera points on the server by viewport and zoom

## Summary
This PR replaces browser clustering of every camera in a state with grid clustering in SQL. The map asks for its view at
its zoom and gets back a few hundred cells at most. The all-points route and the markercluster patch the camera map needed
are gone.

It was verified against the live warehouse and in the browser:
- a national map with no overlapping bubbles;
- clicking down to street level, where single pins open their popups;
- California fitted to its bounds and showing only its own cameras.

Verdict: approve with nits.

## Scope of Change
- Files changed: 9 (see the shortstat in the PR); no generated files
- Areas touched: api, web_app, web_docs
- Commits: 88024caa perf(deflock): cluster camera points on the server by viewport and zoom
- Range reviewed: `merge-base(main)..88024caa`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | on the PR head; must be green before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
  - Every count is `count(*)` over `public.alpr_camera`.
  - The overlap merge sums real counts.
  - When nothing is published, the map shows "No … cameras are mapped" (`available: false`).
- **Personal data:** clean. The data is camera positions and operator tags; no user location is stored. The bbox is used for one query and then cached as a rounded view key only.
- **Destructive changes:** none. No data or warehouse changes.

## Strengths
- The response size is bounded by the screen, not by the data. California dropped from several MB to 3.5 KB.
- The SQL is parameterized. `bbox` is parsed and clamped, `zoom` is bounded 0–20, and bad input returns 422.
- The padded, rounded bbox keeps edge cells off screen and makes small pans hit the cache.
- `mergeClose` and `paddedBbox` are pure functions with unit tests.
- Using the shared #2279 helpers (round icons, `MAP_LIMITS`, `FitAndFloor`) keeps the camera and data center maps consistent.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/alpr_camera_points.py`: the in-process cache is per worker and cleared wholesale at 512 entries.
  - That's fine at this scale.
  - A shared cache (or a pre-aggregated mart per zoom) would help if traffic grows.
- `CameraClusterMap.tsx`: `INDIVIDUAL_ZOOM = 17` is duplicated from the API. If one changes, the other must too.
  - The comment says so.
  - The response could carry the value instead.
- Removing the national "click a state to open it" drill is a deliberate behaviour change (zooming replaces it). The PR body says so.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `perf/2308-…`, `Closes #2308`; issue has the four parts |
| Conventional Commits | ✅ | co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | API route only |
| dbt for transformations | ✅ | serving-time aggregation of a served mart, no new transformation logic |
| Naming / Keys / Calendar years | n/a | no model change |
| Scope label matches filter | ✅ | state view passes `state=`; title `… · California` |
| Match evidence | n/a | |
| Docs | ✅ | deflock-alpr-cameras.md "On the map" |
| Telemetry and logging | ✅ | `alpr-cameras.clusters` span with zoom, state and cluster count; loguru |
| Tests | ✅ | route (counts, tags, state, cache, 422s, unpublished), cell size, `paddedBbox`, `mergeClose` |
| Shared libraries | n/a | |

## Test Coverage
- Ran locally: pytest (6), ruff, tsc, vitest (stance, home, cameraPopup: 361; helper tests: 11).
- Checked against the live warehouse with curl and in the browser.
- Not automated: the Leaflet drawing itself, which was checked in the browser instead.

## Verdict
**approve-with-nits.** The nits are optional follow-ups.
