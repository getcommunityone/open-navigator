---
pr: 2901
branch: feat/2893-legislation-api
title: "feat(api): /api/legislation list and facets by type, subtype, status and place"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 6d30e792496d42dd7a9caaa2d2461c7bf53a4559
verdict: approve
---

# PR Review: feat(api): /api/legislation list and facets by type, subtype, status and place

## Summary

Automated review (#648) for PR #2901 on `feat/2893-legislation-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/legislation.py`
- `dbt_project/contracts/legislative_item.odcs.yaml`
- `dbt_project/contracts/local_legislation.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `tests/test_api_legislation.py`
- `web_app/src/lib/api.types.ts`

## CI Status

See the PR checks on `6d30e792496d`.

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
