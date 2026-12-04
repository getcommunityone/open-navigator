---
pr: 1716
branch: fix/1705-one-number-per-count
title: "fix(stories): one number per count on the data center story's screens"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: a62e51f8238ff893a58c55b1891fde392f23277b
verdict: approve
---

# PR Review: fix(stories): one number per count on the data center story's screens

## Summary

Automated review (#648) for PR #1716 on `fix/1705-one-number-per-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/FitDisplay.tsx`
- `web_app/src/components/stance/SitesTimelinePanel.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/DataStory.tsx`
- `web_app/src/utils/chartInsight.test.ts`
- `web_app/src/utils/chartInsight.ts`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/screenBoxes.ts`
- `web_app/src/utils/siteTimeline.test.ts`
- `web_app/src/utils/siteTimeline.ts`
- `web_app/src/utils/stanceEvidence.ts`
- `web_app/src/utils/stanceGame.test.ts`
- `web_app/src/utils/stanceGame.ts`
- `web_app/src/utils/stanceHeadline.test.ts`
- `web_app/src/utils/storyCaption.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_app/src/utils/storySummary.test.ts`
- `web_app/src/utils/storySummary.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `a62e51f8238f`.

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
