---
pr: 2551
branch: fix/2548-town-dots
title: "fix(maps): town marks are equal dots, never sized by meetings"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 4d0671691ad03c1102144af98014e842bc04ad83
verdict: approve
---

# PR Review: fix(maps): town marks are equal dots, never sized by meetings

## Summary

Automated review (#648) for PR #2551 on `fix/2548-town-dots`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2548/after-home-al.png`
- `pull_requests/assets/2548/after-story-al.png`
- `pull_requests/assets/2548/before-home-al.png`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/StoryCountyMap.shapes.test.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/utils/censusMapTransforms.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2548-town-dots.md`

## CI Status

See the PR checks on `4d0671691ad0`.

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
