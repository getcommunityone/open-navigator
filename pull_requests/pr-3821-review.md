---
pr: 3821
branch: feat/2919-special-districts-quality-row
title: "feat(data-explorer): special districts row and Census list source on the website quality page"
author: claude (cloud worker 3)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(data-explorer): special districts row and Census list source on the website quality page

## Summary
This PR adds `primary_from_census_cog` to the primary-source macro. The quality export writes a `special_district` row and reads the new column. When a mart predates the column, the export writes null rather than inventing 0. The dashboard shows the special districts row and a "Census list" source. Every new figure traces to `public.special_districts` or the `dq_*` marts, and a missing relation means no row. The PR is held for a dbt rebuild (macro change), and the JSON can only be regenerated on the local warehouse. Verdict: approve-with-nits. Do not merge until the owner schedules the rebuild.

## Scope of Change
- Files changed: 6 (+~200 / -~5)
- Areas touched: dbt_project (macro), packages/ingestion, web_app, web_docs
- Commits: 1c7a432 feat(data-explorer): special districts row and Census list source on the website quality page
- Range reviewed: `bea129f72b9a..1c7a432`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (no API change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The row draws only real export counts and draws nothing when they are absent or zero. Test counts stay in the tests.
- Personal data / privacy: clean. The page shows aggregate counts only.
- Destructive or bulky data changes: clean. Adding one column to an incremental mart is covered by `on_schema_change: append_new_columns`.

## Strengths
- The null-not-zero guard for the new column means the export keeps working against a warehouse that hasn't been rebuilt.
- The column check follows the cursor's schema (`gold` fallback, #2759).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `EntityQualityDashboard.tsx`, the combined towns row (`sum('primary_from_census_cog')`) turns two nulls into 0. The source card hides zero rows by default, so nothing wrong is drawn. Keeping it null would be stricter.
- `dbt parse` wasn't run here (no profile or warehouse). The macro line copies its neighbours.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #2919 |
| Conventional Commits | Yes | |
| dbt for transformations | Yes | The counts stay in SQL (macro / export reading a served table) |
| No fabricated data | Yes | Null or absent when unknown |
| Docs with the change | Yes | `jurisdiction-website-matching.md` |
| dbt changes held | Yes | Labelled `hold: dbt rebuild` |

## Test Coverage
- `packages/ingestion/tests/test_export_quality_json_2919.py` has 6 tests, and 12 pass together with the mapping publish tests.
- 4 dashboard vitest tests, including the row being absent without data.
- Not run: the dbt build and JSON regeneration (local warehouse).

## Verdict
approve-with-nits. Held for the owner's dbt rebuild.
