---
pr: 5016
branch: feat/5009-public-safety-news-events
title: "feat(places): add public safety news, events, topic badges, and Jev classifier (#5009)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: baea80d9a209a1a9f1cfefa13d5f0953b52f3fdf
verdict: approve
---

# PR Review: feat(places): add public safety news, events, topic badges, and Jev classifier (#5009)

## Summary

Automated review (#648) for PR #5016 on `feat/5009-public-safety-news-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/models/staging/_schema_stg_jev__public_safety_news.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_jev__public_safety_news.sql`
- `packages/llm/src/llm/typesafe/classify_public_safety_news.py`
- `packages/llm/tests/test_classify_public_safety_news.py`
- `tests/test_api_news.py`
- `web_app/src/api/news.ts`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/hooks/usePlaceNews.ts`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `baea80d9a209`.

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
