---
pr: 5236
branch: feat/2355-continuum-of-care
title: "feat(hud): load Continuum of Care contacts and the places each one covers (#2355)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 675f5d47e73c88278c328b80e554784306a06978
verdict: approve
---

# PR Review: feat(hud): load Continuum of Care contacts and the places each one covers (#2355)

## Summary

Automated review (#648) for PR #5236 on `feat/2355-continuum-of-care`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_continuum_of_care.yml`
- `dbt_project/models/intermediate/int_continuum_of_care_area_piece.sql`
- `dbt_project/models/marts/_schema_continuum_of_care.yml`
- `dbt_project/models/marts/continuum_of_care.sql`
- `dbt_project/models/marts/continuum_of_care_jurisdiction.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_hud__continuum_of_care_area.sql`
- `dbt_project/models/staging/stg_hud__continuum_of_care_contact.sql`
- `dbt_project/tests/assert_every_county_has_one_main_continuum_of_care_2355.sql`
- `packages/ingestion/src/ingestion/hud/continuum_of_care.py`
- `packages/ingestion/tests/test_continuum_of_care_2355.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/continuums-of-care.md`

## CI Status

See the PR checks on `675f5d47e73c`.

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
