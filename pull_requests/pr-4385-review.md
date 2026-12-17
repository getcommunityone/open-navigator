---
pr: 4385
branch: feat/4219-local-news-tab
title: "feat(places): a Local News tab on a town's pages, from the stories we hold (#4219)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 1b0800b58ece3fa16f00763ef08dbc3135bc5036
verdict: approve
---

# PR Review: feat(places): a Local News tab on a town's pages, from the stories we hold (#4219)

## Summary

Automated review (#648) for PR #4385 on `feat/4219-local-news-tab`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `tests/test_api_news.py`
- `web_app/src/App.tsx`
- `web_app/src/api/news.ts`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/hooks/usePlaceNews.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/TownNews.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `1b0800b58ece`.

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
