---
pr: 4009
branch: feat/3513-place-county-nces-districts
title: "feat(dbt): place_county links school districts to every county from the NCES file"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2, the session that wrote the change)
verdict: approve-with-nits
---

# PR Review: feat(dbt): place_county links school districts to every county from the NCES file

## Summary

`place_county` now takes school districts' counties from the NCES relationship file (every county, with land share),
keeping the point lookup only for districts the file lacks, plus a coverage test. Held with `hold: dbt rebuild`.

## Scope of Change

- Files changed: 7, plus this review
- Areas touched: dbt (staging, marts, tests), web_docs
- Range reviewed: `origin/main..feat/3513-place-county-nces-districts`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean; the coverage figure is left "not measured yet" rather than estimated.
- **Personal data:** none.
- **Destructive changes:** none. `place_county` is rebuilt as a table, as before; the PK and grain are unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Until the bronze table is loaded, the `stg_nces__school_district_county` source doesn't exist, and a build of
  `place_county` fails on the missing relation. The owner loads the file before the rebuild (the PR says so).
- The test's fail bound (37) is a ratchet from the pre-file gap; lower it after the first load.
- The synthetic check stubbed PostGIS; the spatial branch (`district_point`) is unchanged apart from the `not exists`.

## Compliance

| Rule | Result |
|---|---|
| Issue first | Branch `feat/3513-…`, `Refs #3513`; Attributes table copied |
| dbt for transformations | yes |
| Keys | `place_county` PK and FKs unchanged; CHECK and accepted_values updated together |
| Calendar years | `vintage_year` integer from staging |
| dbt DAG | `dbt ls --select place_county+`: 4 edition models downstream, no column change |
| Docs | weekly-edition-design.md |
| Tests | new singular test, staging schema tests; SQL run on synthetic rows |

## Verdict

approve-with-nits. Do not merge without the owner: `hold: dbt rebuild`.
