---
pr: 5612
branch: feat/5593-follow-kept-undo
title: "feat(web_app): a follow pressed before signing in is kept, and Save, Follow and Remove can be undone (#5593)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: c5a98e7a7719929d6a62e44c6afee95acc1ea35e
verdict: approve
---

# PR Review: feat(web_app): a follow pressed before signing in is kept, and Save, Follow and Remove can be undone (#5593)

## Summary

Automated review (#648) for PR #5612 on `feat/5593-follow-kept-undo`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/components/AlertBell.tsx`
- `web_app/src/components/DecisionCardList.tsx`
- `web_app/src/components/FollowTargetButton.test.tsx`
- `web_app/src/components/FollowTargetButton.tsx`
- `web_app/src/components/Layout.tsx`
- `web_app/src/components/NewsletterSignup.test.tsx`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/Notice.css`
- `web_app/src/components/Notice.test.tsx`
- `web_app/src/components/Notice.tsx`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/SaveDecisionButton.tsx`
- `web_app/src/components/StoryLenses.tsx`
- `web_app/src/components/feed/WeeklyBox.tsx`
- `web_app/src/components/settings/SavedDecisions.tsx`
- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/contexts/keptFollow.test.tsx`
- `web_app/src/hooks/useKeptFollow.ts`
- `web_app/src/lib/follows.ts`
- `web_app/src/lib/follows.undo.test.ts`
- `web_app/src/lib/notice.test.ts`
- `web_app/src/lib/notice.ts`
- `web_app/src/lib/pendingFollow.test.ts`
- `web_app/src/lib/pendingFollow.ts`
- `web_app/src/lib/savedDecisions.test.ts`
- `web_app/src/lib/savedDecisions.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/MapsPage.tsx`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/pages/Settings.tsx`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/follows-and-subscriptions.md`
- `web_docs/docs/development/saved-decisions.md`

## CI Status

See the PR checks on `c5a98e7a7719`.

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
