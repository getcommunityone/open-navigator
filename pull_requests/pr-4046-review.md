---
pr: 4046
branch: feat/3978-osm-entertainment-locations
title: "feat(osm): bronze loader for entertainment venues and parks from a local extract"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: cloud worker 3 (coordinator)
verdict: approve-with-nits
---

# PR Review: feat(osm): bronze loader for entertainment venues and parks from a local extract

## Summary
Adds `ingestion.osm.entertainment_locations`. It reads a local OSM GeoJSON extract, classifies features into music
venue, arena or stadium, and park, and builds rows with a point and an OSM link. Rows go to a new bronze table only
with `--write`. There is no network code, the run is a dry run by default, and 28 offline tests pass. Approve.

## Scope of Change
- Files changed: 4 (module, tests, docs page, this review)
- Areas touched: packages/ingestion, web_docs
- Range reviewed: `origin/main..feat/3978-osm-entertainment-locations`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. Imports are standard library, loguru and the sibling OSM module only: no HTTP client, no Overpass. Places are
public features. Every value comes from the extract. The bronze table is created with `IF NOT EXISTS` and upserted,
never dropped.

## Strengths
- It reuses `ring_centroid` and the shape of `data_center_footprints` (DDL, writer, CLI).
- The docs carry the ODbL credit and say what OSM coverage leaves out.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `--state` relies on `addr:state`, which many parks lack. The docs say so, and the dbt jurisdiction match is the
  real filter.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/, `python -m` CLI | ✅ |
| Scraping (bulk extract, no live query loop) | ✅ |
| No fabricated data | ✅ |
| Docs with the change | ✅ entertainment-locations-layer.md |

## Test Coverage
28 offline tests: classification table, centroids, id forms, unnamed features skipped, dedupe, both readers, the writer
on a fake connection, dry run.

## Verdict
approve-with-nits
