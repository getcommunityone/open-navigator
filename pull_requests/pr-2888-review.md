---
pr: 2888
branch: feat/2872-special-districts
title: "feat(dbt): special_districts mart and Census websites for every government"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 1604a768fdb976cef568235a954d65af094cea85
verdict: approve
---

# PR Review: feat(dbt): special_districts mart and Census websites for every government

## Summary

Automated review (#648) for PR #2888 on `feat/2872-special-districts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/models/marts/_schema_special_districts.yml`
- `dbt_project/models/marts/jurisdiction_mapping_analysis.sql`
- `dbt_project/models/marts/jurisdictions.sql`
- `dbt_project/models/marts/special_districts.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_census__government_unit.sql`
- `web_docs/docs/data-sources/census-government-units.md`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `1604a768fdb9`.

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
