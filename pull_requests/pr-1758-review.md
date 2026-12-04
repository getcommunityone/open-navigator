---
pr: 1758
branch: fix/1731-phone-fit-settles-once
title: "fix(stories): on a phone a chart is painted once, in its final place, and the linked screen is in view from the first frame"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 4ab6c0aaee6c8831aaec17525fb97479ddae094b
verdict: approve
---

# PR Review: fix(stories): on a phone a chart is painted once, in its final place, and the linked screen is in view from the first frame

## Summary

Automated review (#648) for PR #1758 on `fix/1731-phone-fit-settles-once`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/matrix-squares.check.mjs`
- `web_app/e2e/site-squares.check.mjs`
- `web_app/e2e/story-load-steady.check.mjs`
- `web_app/src/components/stance/ActiveScreen.test.tsx`
- `web_app/src/components/stance/ActiveScreen.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/StatRow.tsx`
- `web_app/src/components/stance/StoryScreenFrame.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/StoryVoteScreens.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/components/stance/chartFitHeight.test.ts`
- `web_app/src/components/stance/chartFitHeight.ts`
- `web_app/src/components/stance/fitZoom.test.ts`
- `web_app/src/components/stance/fitZoom.ts`
- `web_app/src/components/stance/useActs.test.ts`
- `web_app/src/components/stance/useActs.ts`
- `web_app/src/components/stance/useChartWidth.ts`
- `web_app/src/components/stance/useScreenFit.ts`
- `web_app/src/components/stance/useStoryScreens.ts`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/unitMatrix.test.ts`
- `web_app/src/utils/unitMatrix.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`

## CI Status

See the PR checks on `4ab6c0aaee6c`.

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
