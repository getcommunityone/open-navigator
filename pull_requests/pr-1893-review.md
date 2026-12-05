---
pr: 1893
branch: fix/1709-review-copy-layout
title: "fix(stories): fix the copy and layout faults from the December reviews"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 32a7861f5beaed28990ba00c765b42ab2fe158eb
verdict: approve
---

# PR Review: fix(stories): fix the copy and layout faults from the December reviews

## Summary

Automated review (#648) for PR #1893 on `fix/1709-review-copy-layout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/stance/ChartPanel.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/UnitMatrixChart.tsx`
- `web_app/src/components/stance/storyCharts.css`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/hotTopics.test.ts`
- `web_app/src/utils/hotTopics.ts`
- `web_app/src/utils/unitMatrix.test.ts`
- `web_app/src/utils/unitMatrix.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `32a7861f5bea`.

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
