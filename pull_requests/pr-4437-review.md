---
pr: 4437
branch: feat/4220-public-safety-stations
title: "feat(map): fire and EMS and police stations on the map (#4220)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: c4bd9b727bbbb482d4eb979422d7230bb4484e66
verdict: approve-with-nits
---

# PR Review: fire and EMS and police stations on the map (#4220)

## Summary

Adds the USGS National Structures Dataset's fire/EMS and police stations: a package loader
(`ingestion.usgs.structures`), `stg_usgs__structure` and the `public_safety_station` mart (placed in town and county by
point-in-polygon), two clustered API routes under `/api/public-safety/`, and a **Stations** layer on the Fire and EMS
and Police staffing topics.

## Checks

- dbt build of both models with their tests: PASS=28, ERROR=0. 51,993 fire/EMS and 18,187 police rows; 50 unplaced.
  Tuscaloosa: 10 fire and 5 police in the city, 4 fire in the county.
- pytest 42 passed (API, loader, cache allowlist); ruff clean. tsc clean; vitest map layers 47 passed; eslint 0 errors.
- ODCS contract regenerated for the new served mart.

## Rules

- **No fabricated data:** every count and card field comes from the source; empty fields are left out; no phone is
  shown because USGS has none.
- **Keys:** PK `public_safety_station_id`; FKs to `jurisdictions` for town and county, enforced contract.
- **Scraping:** federal government service; identifies as `open-navigator`, 2 s between pages, one retry on a dropped
  connection, stops on 403/429.
- **Privacy / neutrality:** public facilities only; no people, no positions.
- **UX:** one locations layer, shown only on the two topics it belongs to; legend and USGS credit from the shared
  point-layer spec; server-side clustering.
- **Docs:** `web_docs/docs/development/public-safety-stations-layer.md`.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### Nits

- The layer switch says "Stations" on both topics; "Fire and EMS stations" / "Police stations" would read better.
- `StationClusterMap.tsx` exports helpers alongside components (react-refresh warning), as the other cluster maps do.
