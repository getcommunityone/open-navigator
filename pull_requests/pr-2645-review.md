---
pr: 2645
branch: fix/2594-panel-row-links
title: "fix(home): each numbers-card row opens the list it counts; sites switch the map's layer"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 6fec697fa6acf887a0fea47997a29c5f42551be6
verdict: approve
---

# PR Review: fix(home): each numbers-card row opens the list it counts; sites switch the map's layer

## Summary

Automated review (#648) for PR #2645 on `fix/2594-panel-row-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2594/after-rows.png`
- `pull_requests/assets/2594/after-site-zoom.png`
- `pull_requests/assets/2594/after-sites.png`
- `pull_requests/assets/2594/before-rows.png`
- `web_app/src/components/home/HomeOutcomesScroller.css`
- `web_app/src/components/home/HomeOutcomesScroller.test.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/NewsBlock.tsx`
- `web_app/src/utils/dataStory.test.ts`
- `web_app/src/utils/dataStory.ts`
- `web_app/src/utils/homeOutcomes.test.ts`
- `web_app/src/utils/homeOutcomes.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2594-panel-row-links.md`

## CI Status

See the PR checks on `6fec697fa6ac`.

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
