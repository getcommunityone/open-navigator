---
pr: 3816
branch: feat/2216-story-state-path-urls
title: "feat(seo): state story pages as path URLs (/stories/<slug>/<state>)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 1bcf36a020da4d1f64d9cf125b9e9c87400110c1
verdict: approve
---

# PR Review: feat(seo): state story pages as path URLs (/stories/<slug>/<state>)

## Summary

Automated review (#648) for PR #3816 on `feat/2216-story-state-path-urls`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/seo.py`
- `tests/test_seo.py`
- `web_app/src/App.tsx`
- `web_app/src/components/HeaderPlaceScope.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/mapNoStoryDrill.test.ts`
- `web_app/src/hooks/usePlacePick.ts`
- `web_app/src/hooks/useStickyPlace.ts`
- `web_app/src/hooks/useStorySearchParams.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/routeMeta.test.ts`
- `web_app/src/utils/routeMeta.ts`
- `web_app/src/utils/storyPath.test.ts`
- `web_app/src/utils/storyPath.ts`
- `web_app/src/utils/topicsYoy.test.ts`
- `web_app/src/utils/topicsYoy.ts`
- `web_docs/docs/operations/seo-sitelinks.md`

## CI Status

See the PR checks on `1bcf36a020da`.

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
