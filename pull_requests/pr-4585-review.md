---
pr: 4585
branch: fix/4566-neutral-story-wording
title: "fix(stories): neutral, complete wording on the data center story, rankings and alerts (#4566)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: b4f2885072bc10a78f7a535f82c6f02f0f3e3861
verdict: approve-with-nits
---

# PR Review: fix(stories): neutral, complete wording on the data center story, rankings and alerts (#4566)

## Summary

Automated review (#648) for PR #4585 on `fix/4566-neutral-story-wording`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_centers.py`
- `tests/test_api_data_center_concerns.py`
- `web_app/src/api/storyDrill.ts`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/TopicAlertSwitch.test.tsx`
- `web_app/src/components/home/SidesKpiRow.test.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/officialsCount.test.ts`
- `web_app/src/components/home/officialsCount.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/spokeFilter.test.tsx`
- `web_app/src/components/home/storyColors.test.ts`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/components/rankings/StanceGauge.test.tsx`
- `web_app/src/components/rankings/StanceGauge.tsx`
- `web_app/src/components/stance/CompareMenu.test.tsx`
- `web_app/src/components/stance/CompareMenu.tsx`
- `web_app/src/components/stance/DumbbellChart.tsx`
- `web_app/src/components/stance/DumbbellRows.tsx`
- `web_app/src/components/stance/HowCalculated.test.tsx`
- `web_app/src/components/stance/KpiDrill.tsx`
- `web_app/src/components/stance/PositionsSummary.tsx`
- `web_app/src/components/stance/ProgressPips.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/StoryProgress.tsx`
- `web_app/src/components/stance/countyMapWords.ts`
- `web_app/src/components/stance/fitParts.test.ts`
- `web_app/src/components/stance/fitParts.ts`
- `web_app/src/components/stance/storyNav1678.test.tsx`
- `web_app/src/components/stance/useScreenFit.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/dataCenterJobs.test.ts`
- `web_app/src/lib/dataCenterJobs.ts`
- `web_app/src/pages/BrowseAllTopics.tsx`
- `web_app/src/pages/DataCenters.tsx`
- …and 35 more

## CI Status

See the PR checks on `b4f2885072bc`.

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
