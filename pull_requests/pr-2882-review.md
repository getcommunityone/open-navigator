---
pr: 2882
branch: feat/2835-nonprofit-workforce-grants
title: "feat(api): open workforce grants for nonprofits on the Jobs and workforce story"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 4f390bae96d20a63bdb5161742a9dbe02bc6044b
verdict: approve
---

# PR Review: feat(api): open workforce grants for nonprofits on the Jobs and workforce story

## Summary

Automated review (#648) for PR #2882 on `feat/2835-nonprofit-workforce-grants`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/funding_grants.py`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/seeds/_schema_grants_workforce_keyword.yml`
- `dbt_project/seeds/grants_workforce_keyword.csv`
- `tests/test_api_funding_grants.py`
- `web_app/src/api/fundingGrants.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeNonprofitGrants.tsx`
- `web_app/src/components/home/NonprofitGrantsList.test.tsx`
- `web_app/src/components/home/NonprofitGrantsList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/data-sources/grants-gov-opportunities.md`

## CI Status

See the PR checks on `4f390bae96d2`.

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
