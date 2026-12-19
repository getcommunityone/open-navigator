---
pr: 4734
branch: feat/2928-tx-district-boundaries
title: "feat(ingestion): add TX TWDB boundary loader and source priority (#2928)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add TX TWDB boundary loader and source priority (#2928)

## Summary
Adds `--state TX` TWDB support (`tx_twdb_gcd` and `tx_twdb_ra_sld`, `EPSG:4269`) and TX water-district abbreviation normalization to `packages/ingestion/src/ingestion/special_districts/boundaries.py` (+146/-13), extracts shared macro `dbt_project/macros/norm_district_name.sql` (+45), adds `source_priority` scoping to `special_district_boundary.sql` (+35/-52) with a priority unit test in `_schema_special_district_boundary.yml` (+6), adds offline Python tests (+62), and updates `web_docs/docs/development/special-district-boundaries-survey.md` (+14/-4). Closes PR #4728 nits #2 and #3. Refs #2928.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. HTTPS-only download with `core_lib.http.USER_AGENT`, stops on `403`/`429`, reads zip streams directly (no Zip-Slip), drops extra contact/attribute fields, additive bronze upsert, local non-`serving` mart.
- **Correctness & conventions:** Clean. SQL macro matches Python `_TYPE_EXPAND` rule order exactly; `source_priority` preserves strict 1:1 cardinality. Branch `feat/2928-tx-district-boundaries` (slug 22 chars), `Refs #2928`, Jira Attributes table (`#2870` / `CIV-2.2` / `SCRUM-1591` / `SCRUM-1809`), `jcbowyer`, docs updated in same PR, no overlap with open PRs `#4730`–`#4733`.

## Verification
- Full diff and open PR list inspected directly.
- Author reported: `pytest` (`14 passed`), `ruff check` clean, `dbt parse --quiet` OK, Postgres macro check 6/6, and live `bronze` load (`101/101` `tx_twdb_gcd` + `38/38` `tx_twdb_ra_sld`; `105/139 = 75.5%` match vs TX Census).
- Live `dev` `dbt_guard` build of `special_district_boundary` is queued behind external `pid 2416544`; wait for CI checks to turn green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/ingestion/src/ingestion/special_districts/boundaries.py:449-460`: Order-dependent fallback (`DIST_NUM` → `GWPACODE` on collision) could swap IDs if a future shapefile reorders rows sharing `DIST_NUM`; consider a deterministic composite key if reloading often.
- `dbt_project/macros/norm_district_name.sql`: Consider moving the outer `regexp_replace(..., '[^a-z0-9]+', ' ', 'g')` into the macro itself.
- Verify the live PostGIS `geometry(MultiPolygon, 4269)` contract & unit-test cast once `pid 2416544` clears (carried from PR #4728).
