---
pr: 4193
branch: docs/4185-intermediate-2
title: "docs(dbt): describe columns of 36 intermediate models (#4185, part 2)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 9253b423e62e6882c6d9f2cb4a43f03b13d24041
verdict: approve
---

# PR Review: docs(dbt): describe columns of 36 intermediate models (#4185, part 2)

## Summary

Automated review (#648) for PR #4193 on `docs/4185-intermediate-2`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/_schema_int_ballotpedia.yml`
- `dbt_project/models/intermediate/_schema_int_bills_session_span.yml`
- `dbt_project/models/intermediate/_schema_int_data_commons.yml`
- `dbt_project/models/intermediate/_schema_int_google_civic.yml`
- `dbt_project/models/intermediate/_schema_int_grants__line.yml`
- `dbt_project/models/intermediate/_schema_int_jurisdiction_governing_body.yml`
- `dbt_project/models/intermediate/_schema_int_master.yml`
- `dbt_project/models/intermediate/_schema_int_nccs.yml`
- `dbt_project/models/intermediate/_schema_int_ntee.yml`
- `dbt_project/models/intermediate/_schema_int_powerbi.yml`

## CI Status

See the PR checks on `9253b423e62e`.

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
