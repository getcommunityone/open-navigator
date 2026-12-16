---
pr: 4075
branch: feat/3687-loading-kit
title: "feat(web_app): one loading kit, with a spinner card and a moving county outline on maps (#3687)"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: b29a7580d6a05a8702320fa72e6387cdadbc2527
verdict: approve-with-nits
---

# PR Review: feat(web_app): one loading kit, with a spinner card and a moving county outline on maps (#3687)

## Summary

Automated review (#648) for PR #4075 on `feat/3687-loading-kit`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/loading-states.check.mjs`
- `web_app/e2e/state-view.check.mjs`
- `web_app/e2e/ux-grade-shots.mjs`
- `web_app/src/components/AdminLayout.tsx`
- `web_app/src/components/LazyRouteBoundary.tsx`
- `web_app/src/components/batch/stageTable.ts`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/homeTopicFacts.test.ts`
- `web_app/src/components/loading/Bar.tsx`
- `web_app/src/components/loading/CardsSkeleton.tsx`
- `web_app/src/components/loading/InlineSkeleton.tsx`
- `web_app/src/components/loading/LoadError.tsx`
- `web_app/src/components/loading/LoadingStatus.tsx`
- `web_app/src/components/loading/PageSkeleton.tsx`
- `web_app/src/components/loading/PanelSkeleton.tsx`
- `web_app/src/components/loading/Spinner.tsx`
- `web_app/src/components/loading/TableSkeleton.tsx`
- `web_app/src/components/loading/loading.css`
- `web_app/src/components/loading/loadingKit.guard.test.ts`
- `web_app/src/components/loading/loadingKit.test.tsx`
- `web_app/src/components/loading/loadingStore.ts`
- `web_app/src/components/loading/words.ts`
- `web_app/src/components/stance/BasisLine.test.tsx`
- `web_app/src/components/stance/BasisLine.tsx`
- `web_app/src/components/stance/MapSkeleton.css`
- `web_app/src/components/stance/MapSkeleton.test.tsx`
- `web_app/src/components/stance/MapSkeleton.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/main.tsx`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_app/src/pages/CommunitySite.tsx`
- …and 10 more

## CI Status

See the PR checks on `b29a7580d6a0`.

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

**approve-with-nits**
