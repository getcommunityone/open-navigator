---
pr: 4544
branch: feat/4222-school-geocodes
title: "feat(schools): a point for every public school from the NCES EDGE geocodes (#4222)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: d067a2d3ae05191e382a1adc8fbb04b733ba7f1e
verdict: approve
---

# PR Review: feat(schools): a point for every public school from the NCES EDGE geocodes (#4222)

## Summary

Automated review (#648) for PR #4544 on `feat/4222-school-geocodes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/public_school.odcs.yaml`
- `dbt_project/models/marts/_schema_public_school.yml`
- `dbt_project/models/marts/public_school.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/ingestion/src/ingestion/nces/school_geocodes.py`
- `packages/ingestion/tests/test_nces_school_geocodes_4222.py`
- `web_docs/docs/development/public-schools.md`

## CI Status

See the PR checks on `d067a2d3ae05`.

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
