---
pr: 4737
branch: fix/2928-boundary-unit-test-sql
title: "fix(dbt): use format: sql with ST_GeomFromEWKT in #2928 unit test"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: fix(dbt): use format: sql with ST_GeomFromEWKT in #2928 unit test

## Summary
Switches the two PostGIS geometry-bearing unit-test fixtures (`stg_census_boundary` and `bronze_special_district_boundary`) in `dbt_project/models/marts/_schema_special_district_boundary.yml` (+26/-14) to `format: sql` with `ST_GeomFromEWKT(...)` and explicit `::text` casts, fixing `dbt-postgres`'s `cast('...' as USER-DEFINED)` syntax error (`Refs #2928`).

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Unit-test fixture YAML only; matches PR #4723 convention.
- **Conventions & sync:** Clean. Every fixture row, column, SRID, and polygon is preserved verbatim. Branch `fix/2928-boundary-unit-test-sql` (slug 22 chars), `Refs #2928`, Jira Attributes table (`#2870` / `CIV-2.2` / `SCRUM-1591` / `SCRUM-1809`), `jcbowyer` (`Trusted author` passed), no overlap with open PR `#4732`.

## Verification
- Full diff and open PR list inspected directly.
- Author reported live `dev` `hosting.dbt_guard -- build --select special_district_boundary` passed `PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7` (`2,654` rows, `2,654` valid SRID `4269` MultiPolygons: CO `2,516/13/20`, TX GCD `79`, TX RA_SLD `26`).
- Wait for CI checks (currently `IN_PROGRESS`) to turn green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
None.
