---
pr: 4541
branch: feat/3117-places-zcta
title: "feat(survey): CDC PLACES ZIP-area estimates in bronze and survey_zcta_estimate (#3117)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 053d04ea9b0d3e45a80eacdf52f956425247a5ad
verdict: approve-with-nits
---

# PR Review: PLACES ZIP-area estimates, data part (#3117)

## Summary

Adds a `zcta` level to the PLACES loader and a contracted `survey_zcta_estimate` mart, published to `public` like the
county table. API and map come next under the same issue (Refs).

## Checks

- One polite fetch (29,983 rows); mart 29,947 rows, PK/FK enforced by contract; dbt build passes.
- Loader, hosting, ODCS and public-list tests pass (505).

## Rules

- No fabricated data: no-estimate ZIP areas have no row; nothing is imputed.
- Python only ingests; county assignment is in dbt. New code in `packages/`.
- Public-domain CDC data, identified as open-navigator, cached with source.json.

## Nits

- `places.py` keeps 4 older ruff findings (timezone.utc) that main already has.
