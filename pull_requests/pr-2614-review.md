---
pr: 2614
branch: feat/2612-parcel-boundaries-pmtiles
title: "feat(parcels): parcel boundaries near chosen sites, small PMTiles maps, licence tracking"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 9d24954c44e5427bc2ffb2bd98a1cd23046d09fe
verdict: approve
---

# PR Review: feat(parcels): parcel boundaries near chosen sites, small PMTiles maps, licence tracking

## Summary

Automated review (#648) for PR #2614 on `feat/2612-parcel-boundaries-pmtiles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.gitignore`
- `packages/scrapers/src/scrapers/parcels/README.md`
- `packages/scrapers/src/scrapers/parcels/batch_state_parcels.py`
- `packages/scrapers/src/scrapers/parcels/gaps.py`
- `packages/scrapers/src/scrapers/parcels/geometry.py`
- `packages/scrapers/src/scrapers/parcels/seeds/al_manual_overrides.json`
- `packages/scrapers/src/scrapers/parcels/seeds/state_parcel_sources.csv`
- `packages/scrapers/src/scrapers/parcels/sources.py`
- `packages/scrapers/src/scrapers/parcels/tiles.py`
- `packages/scrapers/tests/test_parcel_boundaries_2612.py`
- `pull_requests/pr-2614-review.md`
- `web_docs/docs/development/parcel-boundaries-and-tiles.md`
- `web_docs/sidebars.ts`

## CI Status

See the PR checks on `9d24954c44e5`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
