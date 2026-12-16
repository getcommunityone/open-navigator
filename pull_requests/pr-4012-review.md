---
pr: 4012
branch: feat/2854-parcel-coverage-arcgis-dry-run
title: "feat(parcels): parcel publish coverage table and an ArcGIS dry run"
author: claude (cloud worker 6, round 5)
reviewed_at: 2026-12-16
reviewer: claude (self-review against the rubric, findings verified with tests)
verdict: approve-with-nits
---

# PR Review: feat(parcels): parcel publish coverage table and an ArcGIS dry run

## Summary
Refs #2854. Adds the coverage seed and its generator (with a staleness test that also covers the table in the doc),
and a dry-run-only ArcGIS planner that reuses the existing licence gate and public-field filter. It fetches nothing,
uploads nothing and needs no credentials, so none of the owner-only merge exceptions apply. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: packages/scrapers (two new modules, one seed CSV, one test file), web_docs
- Range reviewed: `origin/main...feat/2854-parcel-coverage-arcgis-dry-run`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks (local `docusaurus build` succeeds) |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none; no credentials are read.
- Fabricated data: none. Every seed row comes from `state_parcel_sources.csv`; the test fixtures use `example.gov` and stay in the test file.
- Personal data: owner names and values are dropped before anything would be published (tested with an `OWNER` field).
- Destructive data changes: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The doc table has 51 rows inside a collapsed `<details>`; once county rows arrive it may want its own page.
- `DOC` is found by walking five parents up from the module; fine in the repo checkout, not in an installed wheel (the CLI is a repo tool).

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New code in `packages/` as `python -m` CLIs, nothing in `scripts/` | ✅ |
| Privacy: parcel owner names never published | ✅ |
| Paid compute / publish outside the repo | ✅ none; upload refused without `--dry-run` |
| No warehouse or `public` change | ✅ |
| Docs with the change | ✅ |

## Test Coverage
`packages/scrapers/tests/test_parcel_coverage_arcgis_2854.py`: 11 passed; all parcel tests 31 passed.

## Verdict
approve-with-nits
