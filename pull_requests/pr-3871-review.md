---
pr: 3871
branch: feat/2763-county-governing-body
title: "feat(dbt): counties with no government point to the same-area city or town"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (data-dbt-specialist read-only pass, findings verified against the code)
verdict: approve
---

# PR Review: feat(dbt): counties with no government point to the same-area city or town

## Summary

Closes #2763. `int_jurisdiction_governing_body` gives each county whose FUNCSTAT is known but not A/B/C either the
same-area active city or town (`same_area_city`) or `governing_basis = 'none'`. `jurisdictions` serves both values,
decisions move to the same-area city, and the place page wording and decision page are updated. **This is a dbt change,
so it is held (`hold: dbt rebuild`) for the owner's rebuild.** It is not otherwise owner-only.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. With no same-area match, the target is null and the basis is `none`. Nothing is guessed.
- **Personal data:** none.
- **Destructive changes:** none. The PR adds rows to an intermediate table and values to a column.

## Findings

Checked by the read-only pass:
- **PK uniqueness:** the new county rows can't overlap the place, subdivision or consolidated-county rows, because the
  type and FUNCSTAT sets are disjoint.
- **Type values:** the values used match `int_jurisdictions`.
- **Null targets:** `relationships` tests ignore nulls.
- **Consumers:** they pass the basis through or filter on named values.

Two should-fix items, both handled in this PR:

1. A county with a null FUNCSTAT would have been read as "no government" and got `none`. Fixed: the model now requires
   a known FUNCSTAT.
2. A `none` basis with no target could have fallen into the "part of the county" wording. This was verified to be
   already safe: `governedBy` returns null without a governing id. A test now pins it.

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- `same_area` computes `st_intersection` three times per candidate pair. The input is only non-government counties,
  so the cost is small.
- The mutual 90% rule prefers the place layer over a town when both match, which is the intended order.

## Checks
- `dbt parse` is clean.
- `npx vitest run src/components/bodies/PlaceGovernance.test.tsx`: 7 passed.
- Not run: `dbt build -s int_jurisdiction_governing_body+` (222 downstream models, no warehouse here) and the
  same_area_city / none counts. These belong to the owner's rebuild.
