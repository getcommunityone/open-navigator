---
pr: 2657
branch: fix/1687-single-series-navy
title: "fix(stories): single-series chart marks are navy, so teal only ever means Spoke for"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 343b58ee6c9ed518b1d96701bfe43f96efb21d91
verdict: approve
---

# PR Review: fix(stories): single-series chart marks are navy, so teal only ever means Spoke for

## Summary

Automated review (#648) for PR #2657 on `fix/1687-single-series-navy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/stance/DumbbellRows.tsx`
- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/HeatYearBoxes.tsx`
- `web_app/src/components/stance/TimelineChart.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/styles/stance.css`
- `web_app/src/utils/houseTheme.ts`
- `web_app/src/utils/singleSeriesColour.test.ts`
- `web_app/src/utils/topicPolicy.ts`
- `web_docs/docs/development/site-usability-refactor-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `343b58ee6c9e`.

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
