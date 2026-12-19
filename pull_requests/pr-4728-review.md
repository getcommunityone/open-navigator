---
pr: 4728
branch: feat/2928-special-district-boundary
title: "feat(dbt): add gold.special_district_boundary mart (#2928)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(dbt): add gold.special_district_boundary mart (#2928)

## Summary
Registers `bronze.bronze_special_district_boundary` in `dbt_project/models/staging/_staging.yml` (+21), adds local (non-`serving`) contracted dbt mart `gold.special_district_boundary` (`special_district_boundary.sql` +152, `_schema_special_district_boundary.yml` +98) with conservative 1:1 matching (`exact_name_and_county`, `exact_name_state_unique`, `name_disambiguated_by_county`) and dbt unit test `special_district_boundary_matches_conservatively`, and updates `web_docs/docs/development/special-district-boundaries-survey.md` (+7/-1) with CO match counts (`2,549 / 3,157` = 80.7%). Refs #2928.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Purely additive local mart (no `serving` tag); bronze drops all mailing addresses upstream; ambiguous ties are excluded rather than guessed.
- **Correctness & contract:** Clean. Matches `special_districts` contract (`PK varchar jurisdiction_id`, `FK -> special_districts`). The two match branches (`c_deg = 1 and b_deg = 1` vs `in_county and c_in_county = 1 and b_in_county = 1`) are mutually exclusive and enforce strict 1:1 cardinality.
- **Conventions & sync:** Clean. Branch `feat/2928-special-district-boundary` (slug 25 chars), `Refs #2928`, Jira Attributes table (`#2870` / `CIV-2.2` / `SCRUM-1591` / `SCRUM-1809`), `jcbowyer`, docs updated in same PR, sole open PR.

## Verification
- Full diff, `special_districts` schema on `origin/main`, PostGIS contract/unit-test grep, and open PR list inspected directly.
- Author reported `dbt parse --quiet` OK and read-only `dev` counts (`2,516` `exact_name_and_county`, `13` `exact_name_state_unique`, `20` `name_disambiguated_by_county`).
- Live `dev` `dbt build --select special_district_boundary` is queued behind external `pid 2416544`.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- First contracted mart on `origin/main` using `data_type: geometry(MultiPolygon, 4269)` and dict-row `"SRID=4326;MULTIPOLYGON(...)"` in a dbt unit test: verify both pass in the queued live `dev` build (switch unit-test fixture to `format: sql` + `ST_GeomFromEWKT(...)` if dict casting fails, as in `#4723`).
- `dbt_project/models/marts/special_district_boundary.sql:310-331,342-363`: duplicated 7-deep `regexp_replace` normalization chain — consider extracting a Jinja macro on next edit.
- Multi-source note: adding a second overlapping boundary source for the same state will inflate `c_deg` above 1 unless scoped by source priority.
