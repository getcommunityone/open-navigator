---
pr: 5227
branch: feat/2536-primary-governing-body
title: "feat(dbt): give every government one main governing body, and say where its name comes from"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: a69734ec8bb3e6886127180207e0d71c03a9df26
verdict: approve
---

# PR Review: feat(dbt): give every government one main governing body, and say where its name comes from

## Summary

Automated review (#648) for PR #5227 on `feat/2536-primary-governing-body`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_bodies.py`
- `dbt_project/contracts/governing_body.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/intermediate/_schema_int_governing_body__source_name.yml`
- `dbt_project/models/intermediate/int_governing_body__source_name.sql`
- `dbt_project/models/marts/_schema_governing_body.yml`
- `dbt_project/models/marts/coverage_daily.sql`
- `dbt_project/models/marts/governing_body.sql`
- `dbt_project/seeds/_schema_governing_body_default_names.yml`
- `dbt_project/seeds/governing_body_default_names.csv`
- `dbt_project/tests/assert_one_primary_governing_body_2536.sql`
- `tests/test_api_governing_bodies.py`
- `tests/test_governing_body_default_names_2536.py`
- `web_app/src/components/bodies/WhoGoverns.test.tsx`
- `web_app/src/components/bodies/WhoGoverns.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/governingBodies.ts`
- `web_app/src/pages/BodyDetail.tsx`
- `web_docs/docs/data-sources/governing-body-names.md`
- `web_docs/docs/development/governing-bodies.md`

## CI Status

See the PR checks on `a69734ec8bb3`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
