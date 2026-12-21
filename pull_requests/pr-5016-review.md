---
pr: 5016
branch: feat/5009-public-safety-news-events
title: "feat(places): add public safety news, events, topic badges, and Jev classifier (#5009)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: a6033eed3c08a2729738ccee51351c5808a13fe5
verdict: approve
---

# PR Review: feat(places): add public safety news, events, topic badges, and Jev classifier (#5009)

## Summary

Automated review (#648) for PR #5016 on `feat/5009-public-safety-news-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `api/routes/place_public_safety.py`
- `dbt_project/models/marts/_schema_news_item_organization.yml`
- `dbt_project/models/marts/_schema_news_item_person.yml`
- `dbt_project/models/marts/news_item_organization.sql`
- `dbt_project/models/marts/news_item_person.sql`
- `dbt_project/models/staging/_schema_stg_jev__public_safety_news.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_jev__public_safety_news.sql`
- `packages/llm/src/llm/typesafe/classify_public_safety_news.py`
- `packages/llm/tests/test_classify_public_safety_news.py`
- `pull_requests/pr-5016-review.md`
- `tests/test_api_news.py`
- `web_app/src/api/news.ts`
- `web_app/src/api/placePublicSafety.ts`
- `web_app/src/components/PlacePhotoHeader.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/hooks/usePlaceNews.ts`
- `web_app/src/hooks/usePlacePublicSafety.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownPublicSafety.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `a6033eed3c08`.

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
