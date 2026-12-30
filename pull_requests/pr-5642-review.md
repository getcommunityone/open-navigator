---
pr: 5642
branch: fix/5637-reels-my-towns-first
title: "fix(web_app): Reels and Home open on the towns you follow, with no National tab for a reader with a town"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 9cbe71463a2b1c8047754336205af20e120da492
verdict: approve
---

# PR Review: fix(web_app): Reels and Home open on the towns you follow, with no National tab for a reader with a town

## Summary

Automated review (#648) for PR #5642 on `fix/5637-reels-my-towns-first`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/home/HomeTiles.test.tsx`
- `web_app/src/components/home/HomeTiles.tsx`
- `web_app/src/components/reels/ReelSearch.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/ReelsStrip.tsx`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_app/src/pages/ReelsPage.actions.test.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/reels-design.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `9cbe71463a2b`.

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
