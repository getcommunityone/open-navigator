---
pr: 5297
branch: fix/5294-news-headlines-own-page
title: "fix(web_app): news headlines open our story page, with both source links"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 2ef2663c362ab086c69413a7e1982ea7d7429dba
verdict: approve
---

# PR Review: fix(web_app): news headlines open our story page, with both source links

## Summary

Automated review (#648) for PR #5297 on `fix/5294-news-headlines-own-page`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/place/PlaceNewsList.test.tsx`
- `web_app/src/components/place/PlaceNewsList.tsx`
- `web_app/src/components/stance/NewsBlock.test.tsx`
- `web_app/src/components/stance/NewsBlock.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/pages/NewsDetail.test.ts`
- `web_app/src/pages/NewsDetail.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/data-sources/internet-archive-local-news.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `2ef2663c362a`.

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
