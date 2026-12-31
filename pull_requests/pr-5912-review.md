---
pr: 5912
branch: feat/5906-uscm-mayors
title: "feat(dbt): show mayors from the US Conference of Mayors' list where no other source names one (#5906)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 227eda0ae9aa43c91401484fb7c542f14237aad0
verdict: approve
---

# PR Review: feat(dbt): show mayors from the US Conference of Mayors' list where no other source names one (#5906)

## Summary

Automated review (#648) for PR #5912 on `feat/5906-uscm-mayors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/macros/is_mayor_title.sql`
- `dbt_project/models/intermediate/_schema_int_uscm__mayor.yml`
- `dbt_project/models/intermediate/int_uscm__mayor.sql`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/_schema_stg_uscm__mayor.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_uscm__mayor.sql`
- `dbt_project/tests/assert_uscm_mayor_is_the_only_mayor.sql`
- `packages/scrapers/src/scrapers/uscm/download_uscm_mayors.py`
- `packages/scrapers/tests/test_uscm_download_stops_5906.py`
- `tests/db/test_uscm_mayor_5906.py`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `227eda0ae9aa`.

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
