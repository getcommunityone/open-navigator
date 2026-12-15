---
pr: 3834
branch: feat/1292-overview-tile-drills
title: "feat(stories): open the Overview's agendas, jobs claims, sites and projects counts"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 64d00520359719d5981ab0394a4325ce8b6ef366
verdict: approve
---

# PR Review: feat(stories): open the Overview's agendas, jobs claims, sites and projects counts

## Summary

Automated review (#648) for PR #3834 on `feat/1292-overview-tile-drills`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/storyDrill.ts`
- `web_app/src/components/stance/KpiDrill.test.tsx`
- `web_app/src/components/stance/KpiDrill.tsx`
- `web_app/src/components/stance/StatRow.test.tsx`
- `web_app/src/components/stance/StatRow.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/utils/dataStory.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `64d005203597`.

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
