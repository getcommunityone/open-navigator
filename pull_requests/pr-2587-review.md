---
pr: 2587
branch: fix/2577-town-websites
title: "fix(dbt): attach town websites to towns, not same-name census places"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 979a1dae34e4532c5c9d1430054f218615fe84e7
verdict: approve
---

# PR Review: fix(dbt): attach town websites to towns, not same-name census places

## Summary

Automated review (#648) for PR #2587 on `fix/2577-town-websites`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/jurisdictions.odcs.yaml`
- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `dbt_project/models/marts/_schema_jurisdictions.yml`
- `dbt_project/models/marts/jurisdictions.sql`
- `dbt_project/models/staging/stg_naco__county.sql`
- `dbt_project/tests/assert_town_websites_attach_to_town.sql`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `979a1dae34e4`.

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
