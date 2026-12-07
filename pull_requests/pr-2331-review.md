---
pr: 2331
branch: feat/2289-serve-homeless-resource
title: "feat(api): serve help near a place from homeless_resource"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 0082ae3672f3241af09d9e810032692f301a0c74
verdict: approve
---

# PR Review: feat(api): serve help near a place from homeless_resource

## Summary

Automated review (#648) for PR #2331 on `feat/2289-serve-homeless-resource`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/homeless_resources.py`
- `dbt_project/contracts/homeless_resource.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `tests/test_api_homeless_resources.py`
- `web_docs/docs/data-sources/homeless-resources.md`

## CI Status

See the PR checks on `0082ae3672f3`.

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
