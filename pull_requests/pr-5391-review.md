---
pr: 5391
branch: fix/5272-withhold-private-shelter-locations
title: "fix(shelters): add read-time private shelter withholding and dbt propagation test (#5272)"
author: owner
reviewed_at: 2026-12-25
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(shelters): add read-time private shelter withholding and dbt propagation test (#5272)

## Summary
Adds read-time defense-in-depth in `api/routes/homeless_resources.py` and a dbt singular test (`dbt_project/tests/assert_homeless_resource_withheld_propagated_5272.sql`) complementing PR #5329 (`264aff5ef`, which updated `homeless_resource.sql` directly). Protects un-rebuilt served copies immediately (aggregate-only local Postgres check confirmed `57` cross-listing rows and `283` expanded-pattern rows currently un-withheld). All tests use synthetic fixtures; zero real shelter names, cities, or addresses appear anywhere.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `_shape_resources` propagates `location_withheld` within the returned page (`LIMIT`); full cross-table propagation relies on `homeless_resource.sql` (#5329) being rebuilt on the warehouse, which the new dbt singular test guards.

## Verification
- `pytest tests/test_api_homeless_resources.py tests/test_api_homeless_resources_withhold_5272.py tests/test_homeless_resource_privacy_5272.py` → `37 passed in 2.13s`.
- `ruff check api/routes/homeless_resources.py tests/test_api_homeless_resources_withhold_5272.py` → clean.
- `dbt compile --select assert_homeless_resource_withheld_propagated_5272` → exit `0`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (synthetic fixtures only; aggregate counts only in PR body).
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
