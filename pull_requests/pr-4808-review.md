---
pr: 4808
branch: feat/2928-wa-district-boundaries
title: "feat(ingestion): add WA DOR 2025 boundary loader (#2928)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add WA DOR 2025 boundary loader (#2928)

## Summary
Adds `--state WA` support for 6 WA DOR Nov 2025 property-tax shapefiles (`Fir2025`, `Hsp2025`, `Cem2025`, `Pud2025`, `Wat2025`, `Prt2025`, `EPSG:2927` → `4269`) to `packages/ingestion/src/ingestion/special_districts/boundaries.py` (+123/-2), keeping only pure county-numbered rows (`^/?(\d+)$`) with deterministic composite IDs (`<layer>:<county_num>:<num>`). Moves the outer `regexp_replace(..., '[^a-z0-9]+', ' ', 'g')` into `dbt_project/macros/norm_district_name.sql` (+18/-15), adds `wa_dor` priority `1` to `special_district_boundary.sql` (+4/-5), adds an offline Python unit test (+43), and updates `web_docs/docs/development/special-district-boundaries-survey.md` (+13/-4). Fixes PR #4734 nits #1 and #2. Refs #2928.

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. HTTPS-only download with `core_lib.http.USER_AGENT`, stops on `403`/`429`, reads zip streams directly (no Zip-Slip), skips ambiguous alpha codes rather than guessing, drops extra fields, local non-`serving` mart.
- **Conventions & sync:** Clean. Branch `feat/2928-wa-district-boundaries` (slug 22 chars), `Refs #2928`, Jira Attributes table (`#2870` / `CIV-2.2` / `SCRUM-1591` / `SCRUM-1809`), `jcbowyer`, docs updated in same PR, no overlap with open PRs `#4761`/`#4763`/`#4806`/`#4807`.

## Verification
- Full diff and open PR list inspected directly.
- Author reported: `pytest` (`15 passed`), `ruff check` clean, `cd dbt_project && dbt parse --quiet` OK, and live `bronze` load (`593/593` valid SRID `4269` polygons; `447/593 = 75.4%` match vs WA Census).
- Wait for CI checks to pass green before merging; live `dev` rebuild of `special_district_boundary` waits for external `pid 206017`.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/ingestion/src/ingestion/special_districts/boundaries.py:510-519`: Consider a short pause between the 6 sequential `dor.wa.gov` ZIP downloads for extra politeness on repeated runs.
- `packages/ingestion/src/ingestion/special_districts/boundaries.py:305-307`: Duplicate `layer:county:num` rows keep only the first polygon (consistent with CO/TX); unioning split features can be a future improvement if needed.
