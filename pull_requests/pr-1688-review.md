---
pr: 1688
branch: fix/1674-stance-colours-only-for-stance
title: "fix(stories): a stance colour means only a stance"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: ad0795e3645af1843eb1a5d52707e57ef2a65697
verdict: approve
---

# PR Review: fix(stories): a stance colour means only a stance

## Summary

Automated review (#648) for PR #1688 on `fix/1674-stance-colours-only-for-stance`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/chart/toneColors.ts`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/storyColors.ts`
- `web_app/src/components/stance/ChartPanel.tsx`
- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/FitDisplayStanceColours.test.tsx`
- `web_app/src/components/stance/PositionBreakdown.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/displayFit.ts`
- `web_app/src/utils/groupColor.ts`
- `web_app/src/utils/houseTheme.ts`
- `web_app/src/utils/screenBoxes.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_app/src/utils/stanceColourRule.test.ts`
- `web_app/src/utils/topicPolicy.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `ad0795e3645a`.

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
