---
pr: 4697
branch: feat/4366-org-spelling-seed
title: "feat(search): add organization_spelling seed and exact-name expansion (#4366)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 75bce73eed973b6d364f244f5eadb14254cdbd29
verdict: approve
---

# PR Review: feat(search): add organization_spelling seed and exact-name expansion (#4366)

## Summary

Automated review (#648) for PR #4697 on `feat/4366-org-spelling-seed`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/seeds/_schema_organization_spelling.yml`
- `dbt_project/seeds/organization_spelling.csv`
- `tests/test_api_search_org_spelling_4366.py`
- `web_docs/docs/development/businesses-search.md`

## CI Status

See the PR checks on `75bce73eed97`.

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
