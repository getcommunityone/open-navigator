---
pr: 2303
branch: feat/2299-shelter-contact-bronze
title: "feat(shelters): keep the shelter's own contact in bronze, never in gold"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 2213c8f1acd6c523638b7cbbf6f752b8d43ef4d6
verdict: approve
---

# PR Review: feat(shelters): keep the shelter's own contact in bronze, never in gold

## Summary

Automated review (#648) for PR #2303 on `feat/2299-shelter-contact-bronze`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`
- `dbt_project/models/staging/shelters/stg_shelter_directory__listing.sql`
- `packages/ingestion/src/ingestion/shelters/directory.py`
- `packages/ingestion/tests/test_shelters.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `2213c8f1acd6`.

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
