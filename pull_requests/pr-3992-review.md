---
pr: 3992
branch: feat/2564-structures-near-points
title: "feat(ingestion): fetch USA Structures buildings near any point set, hospitals first"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve
---

# PR Review: feat(ingestion): fetch USA Structures buildings near any point set, hospitals first

## Summary

A general loader for USA Structures buildings near any named point set, with HIFLD hospitals as the first new set.
Refs #2564; the fetch run and the `hospital_structure` mart (blocked by #2623) remain.

## Scope of Change

- Files changed: 6, plus this review
- Areas touched: packages (ingestion), web_docs
- Range reviewed: `origin/main..feat/2564-structures-near-points`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** none; nothing is served.
- **Personal data:** none. Buildings near hospitals, from a public CC BY 4.0 layer; the loader stores no person.
- **Destructive changes:** none. New bronze table created on first run; upserts only.
- **Scraping:** a public ArcGIS query API, identified as open-navigator, one request a second, with back-off on 429
  and 5xx (the #2557 fetcher, reused).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `ingestion.data_centers.structures` and `--points data_center_site` now do the same thing; the older CLI could later
  delegate to the new one.
- The hospital point query reads `staging.stg_hifld__location` (a dbt view), so it needs dbt to have built staging
  first; the docstring says so.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `feat/2564-…`, `Refs #2564`; the issue has the four parts |
| Conventional Commits | yes, with co-author trailer |
| New Python in `packages/` | yes, `python -m ingestion.structures.near_points` |
| dbt for transformations | the loader does no JSONB extraction; it reads typed staging columns |
| Docs | citations.md, data-center-sites.md |
| Tests | 6 new tests; the #2557 tests still pass |
| Shared libraries | `packages/ingestion` tests: 1714 passed |

## Verdict

approve. Merge once the required checks are green. No dbt model changes, so no `hold: dbt rebuild`.
