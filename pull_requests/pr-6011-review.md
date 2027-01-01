---
pr: 6011
branch: feat/6008-viral-view-badge
title: "feat(reels): show viral badge with verified view counts (#6008)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 92596471d72baee8e70f1345347ac3d20f6fd5c8
verdict: approve
---

# PR Review: feat(reels): show viral badge with verified view counts (#6008)

## Summary

Automated review (#648) for PR #6011 on `feat/6008-viral-view-badge`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelStage.viralClip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/map/MomentRow.tsx`
- `web_app/src/utils/reelChoice.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `92596471d72b`.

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
