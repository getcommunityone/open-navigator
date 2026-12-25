---
pr: 5145
issue: 2642
verdict: approve-with-nits
---

# PR #5145 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2642-osm-footprint-model`, `Refs #2642` (the satellite-view drawing remains); the issue has all four parts.
- **Scans:** no secrets, no fabricated data (every value comes from the OSM bronze table and `data_center_site`), no personal data (buildings and operators are businesses), no destructive data change (two new tables, nothing dropped).
- **Correctness:** the mart picks one outline per site (contains the point first, then nearest within 200 m); the PK, FK, contract, tests and ODCS file are in place; the dbt run and test passed locally (448 sites matched, 351 contain the point). The serving lists include the new table. The ODbL credit is carried in the `attribution` column.
- **Docs:** `data-center-sites.md` updated.

## Nits
- A bounding-box prefilter before `st_dwithin(...::geography)` would help if outlines grow past a few thousand; today the join is small.
- The loader's 12 skipped relations (ring joining) leave a few sites as points.
