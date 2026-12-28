---
pr: 5480
branch: feat/5475-save-follow-vote-row
title: "feat(web_app): Save, Follow and the vote in one row on Reels and Home cards, with a saved list (#5475)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: 128a3e2ea5a783c7c2007ea8bfdfa56ff473756b
verdict: approve
---

# PR Review: feat(web_app): Save, Follow and the vote in one row on Reels and Home cards, with a saved list (#5475)

## Summary

Automated review (#648) for PR #5480 on `feat/5475-save-follow-vote-row`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/DecisionCardList.tsx`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/SaveDecisionButton.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/FeedPostCard.tsx`
- `web_app/src/components/feed/posts.test.ts`
- `web_app/src/components/feed/posts.ts`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/settings/SavedDecisions.tsx`
- `web_app/src/lib/savedDecisions.test.ts`
- `web_app/src/lib/savedDecisions.ts`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/development/saved-decisions.md`

## CI Status

See the PR checks on `128a3e2ea5a7`.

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
