---
pr: 2486
branch: feat/2480-civicpatch-officials
title: "feat(officials): load CivicPatch county, municipal and school-board officeholders (CC0)"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: c89a3637802bff8c1dd30500a85867922e3ba241
verdict: approve
---

# PR Review: feat(officials): load CivicPatch county, municipal and school-board officeholders (CC0)

## Summary

Automated review (#648) for PR #2486 on `feat/2480-civicpatch-officials`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/official_contacts.py`
- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/_schema_stg_civicpatch.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_civicpatch__official.sql`
- `dbt_project/models/staging/stg_civicpatch__person.sql`
- `packages/ingestion/src/ingestion/civicpatch/__init__.py`
- `packages/ingestion/src/ingestion/civicpatch/civic_data.py`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/ma/jurisdictions/municipal/abington-government.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/ma/memberships/municipal/abington-ma-assessor-sam-lee.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/ma/organizations/municipal/abington-ma-assessor.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/ma/people/municipal/broken.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/ma/people/municipal/sam-lee.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/tx/jurisdictions/county/anderson-government.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/tx/memberships/county/anderson-tx-county-commissioner-chapin.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/tx/organizations/county/anderson-tx-county-commissioner.yaml`
- `packages/ingestion/tests/fixtures/civicpatch/data/us/tx/people/county/jane-chapin.yaml`
- `packages/ingestion/tests/test_civicpatch_civic_data.py`
- `tests/test_api_official_contacts.py`
- `web_docs/docs/data-sources/civicpatch.md`
- `web_docs/docs/development/take-action.md`

## CI Status

See the PR checks on `c89a3637802b`.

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
