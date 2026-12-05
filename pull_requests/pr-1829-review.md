---
pr: 1829
branch: fix/1770-bars-not-squares
title: "fix(stories): a split count is drawn as sorted bars with count and share, not a grid of 100 squares"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 739a07bc68e9db7e80a4a1619bf852459ffdaea2
verdict: approve
---

# PR Review: fix(stories): a split count is drawn as sorted bars with count and share, not a grid of 100 squares

## Summary

Automated review (#648) for PR #1829 on `fix/1770-bars-not-squares`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/box-coverage.check.mjs`
- `web_app/src/components/chart/ChartFrame.test.tsx`
- `web_app/src/components/stance/BoxWaffleChart.tsx`
- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/FitDisplayStanceColours.test.tsx`
- `web_app/src/components/stance/NonprofitsPanel.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/TopicPositionsBreakdown.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/utils/barShare.test.ts`
- `web_app/src/utils/displayFit.ts`
- `web_app/src/utils/waffleGrid.test.ts`
- `web_app/src/utils/waffleGrid.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `739a07bc68e9`.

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
