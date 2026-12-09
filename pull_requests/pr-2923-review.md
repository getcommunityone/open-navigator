---
pr: 2923
branch: feat/2916-shaded-meetings-map
title: "feat(map): meetings shade the regions on every topic; dots only on locations tabs"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 7efe06080473c922f503fe7616859b2857340922
verdict: approve
---

# PR Review: feat(map): meetings shade the regions on every topic; dots only on locations tabs

## Summary

Automated review (#648) for PR #2923 on `feat/2916-shaded-meetings-map`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `api/routes/topics.py`
- `pull_requests/pr-2923-review.md`
- `tests/test_api_topic_places.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/shapeMeasure.test.ts`
- `web_app/src/components/home/shapeMeasure.ts`
- `web_app/src/components/home/subjectWords.test.ts`
- `web_app/src/components/stance/LayerSwitch.test.tsx`
- `web_app/src/components/stance/LayerSwitch.tsx`
- `web_app/src/components/stance/StoryCountyMap.shapes.test.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/countyRollup.test.ts`
- `web_app/src/components/stance/countyRollup.ts`
- `web_app/src/components/stance/jobsLayer.test.tsx`
- `web_app/src/components/stance/mapLayer.test.ts`
- `web_app/src/components/stance/mapLayer.ts`
- `web_app/src/components/stance/mapNoStoryDrill.test.ts`
- `web_app/src/components/stance/positionPlaces.test.tsx`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `7efe06080473`.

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
