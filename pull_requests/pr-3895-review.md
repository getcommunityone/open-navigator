---
pr: 3895
branch: fix/3073-school-districts-jurisdictions
issue: 3073
commit: b20a8be31
verdict: approve-with-nits
reviewed_at: 2026-12-15
---

# Review of PR #3895 — `fix(dbt): add missing independent school districts to jurisdictions and set is_government`

**Verdict:** `approve-with-nits`

## Summary
Adds 2,735 missing regular public school districts (elementary-only, secondary-only, and regional) from the NCES CCD LEA directory into `int_jurisdictions` and classifies `jurisdictions.is_government` for all 13,628 school districts against the Census of Governments 2022 (`stg_census__government_unit`), flagging 12,206 independent school districts as governments and 1,422 dependent systems / fictitious TIGER areas as non-governments. All column contracts, deduplication and `NOT EXISTS` guards, non-null boolean invariants, fan-out protections, ODCS/schema parity, regression tests, and docs check out cleanly.

## Blocking Findings
None.

## Should-Fix Findings
None.

## Nits
1. `dbt_project/models/marts/jurisdictions.sql:139-164, 263`: Filtering `AND is_active` inside `census_school_units` (or checking `css.indep_n + css.dep_n > 0`) avoids a theoretical `0 >= 0` edge case if a state ever had only inactive school units.
2. `dbt_project/models/intermediate/int_jurisdictions.sql:375`: Adding `n.school_year DESC NULLS LAST, n.district_name` as tiebreakers to `ORDER BY` makes `DISTINCT ON` fully deterministic.
3. `dbt_project/models/marts/jurisdictions.sql:144-151, 189-196`: Extracting the 3-level `regexp_replace` stopword normalizer into a small dbt macro would avoid duplicating it between `census_school_units` and `quality_filtered_keyed`.
4. `dbt_project/models/marts/jurisdictions.sql:36` & `_schema_jurisdictions.yml:9`: Older comment still cites `82,921 rows` (now `85,656`).
5. `dbt_project/tests/assert_school_district_government_flag.sql`: Could optionally add a spot-check on an all-independent state alongside the 11,500 floor.
