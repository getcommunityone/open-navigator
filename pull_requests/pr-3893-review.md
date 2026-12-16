---
pr: 3893
branch: feat/3712-faith-based-source-and-irs
issue: 3712
commit: cd7f2d6a2
verdict: approve-with-nits
reviewed_at: 2026-12-15
---

# Review of PR #3893 — `feat(resources): faith-based flag from source categories and IRS religious codes`

**Verdict:** `approve-with-nits`

## Summary
PR #3893 (Closes #3712) extends the dbt macro `faith_based_flag` and the `homeless_resource` mart to populate `is_faith_based` and `faith_basis` from two stronger signals ahead of `name_match`: `source_category` (directory category/taxonomy) and `irs_church_or_religious` (IRS Exempt Organizations BMF `foundation = '10'` or NTEE major group `X`, matched by state + trimmed case-insensitive name + city or 5-digit ZIP). `faith_affiliation` from `network` rules is preserved regardless of which basis wins, and `is_faith_based` keeps its `true`-or-`null` invariant. The IRS join is deduplicated via separate `SELECT DISTINCT` city and ZIP CTEs (zero fan-out), the ODCS contract matches `_schema_homeless_resource.yml` verbatim, `assert_faith_based_org_rule_cases.sql` covers all three bases, precedence, and negatives across 27 cases, and `homeless-resources.md` accurately documents the behavior, precedence order, and dated warehouse counts.

## Blocking Findings
None.

## Should-Fix Findings
None.

## Nits
1. `dbt_project/macros/faith_based_flag.sql:51`: Using `synagogues?|mosques?|masjids?` would handle plural taxonomy slugs consistently alongside `church(es)?` and `ministr(y|ies)`.
2. `dbt_project/models/marts/homeless_resource.sql:220-230`: `upper(btrim(state_code))` would be slightly more defensive if any IRS state code were lowercase; also `irs_religious` does not filter to `max(irs_list_date)` (harmless today).
3. `dbt_project/tests/assert_faith_based_org_rule_cases.sql:14-46`: Adding one row with `null::boolean` for `irs_is_religious` would explicitly exercise `coalesce(i.{{ irs_religious_col }}, false)`.
