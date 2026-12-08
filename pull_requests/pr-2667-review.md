---
pr: 2667
branch: fix/2631-home-numbers-card-column
title: "fix(home): numbers card with KPIs always in the left column; hover video below it"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: f4f907ac53ab7fe7b2487b0185a03e12ff2a11dd
verdict: approve
---

# PR Review: fix(home): numbers card with KPIs always in the left column; hover video below it

## Summary

Automated review (#648) for PR #2667 on `fix/2631-home-numbers-card-column`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2631/after-drilled-county-hover.png`
- `pull_requests/assets/2631/after-place-county-hover.png`
- `pull_requests/assets/2631/before-drilled-county-hover.png`
- `pull_requests/assets/2631/before-place-county-hover.png`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/home/calloutPlacement.test.tsx`
- `web_app/src/components/home/calloutPlacement.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2631-numbers-card-always-in-column.md`

## CI Status

See the PR checks on `f4f907ac53ab`.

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
