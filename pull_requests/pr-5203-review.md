---
pr: 5203
branch: feat/2928-zip-special-districts
title: "feat(lookup): list the special districts that serve a ZIP, by boundary, in CO, TX and WA"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 56027bd78aa928c8cb588296d17ab993fa5adbea
verdict: approve
---

# PR Review: special districts for a ZIP, by boundary

## Summary

Adds block points, a `zip_special_district_overlap` table and a `districts_by_boundary` list on the ZIP lookup. Reviewed by
the session that wrote it, not an independent reviewer.

## Checked

- **Keys:** primary key (`zcta`, `jurisdiction_id`) and a foreign key to `special_districts`, both enforced by the contract.
- **Numbers:** 9,058 rows in the build and in a separate trial query. The total for a ZIP counts every block, in any state,
  so a ZIP crossing a state line isn't overstated. The unit test covers overlapping districts and people in none.
- **Coverage is said plainly:** the docs, the table description and the API all say an empty list means no boundary on file.
- **Owner's rule (2026-12-09):** districts are listed and never asked about; a test checks it.
- **Privacy:** the ZIP is used for the query only, never logged or put on a trace span.
- **Source:** three public-domain Census files, one request at a time, named as `open-navigator`. No rows are removed by the
  loader.
- **Failure:** a missing table or a failed query gives an empty list and the lookup still answers (tested).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A block counts wholly on one side of a boundary, so shares near a boundary are close, not exact (documented).
- `resolve_zip` still accepts a `special_district:*` layer, which no table produces.
- `api.types.ts` was already behind the routes on `main`; only this route's types were added.

## Verdict

**approve**
