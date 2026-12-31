---
pr: 5856
branch: feat/5624-my-block-feeds
title: "feat(web_app): My block is a feed on Home and in Reels when signed in (#5624)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 8e551fba1893a4c59098b6b144a51153e60d0692
verdict: approve
---

# PR Review: feat(web_app): My block is a feed on Home and in Reels when signed in (#5624)

## Summary

Automated review (#648) for PR #5856 on `feat/5624-my-block-feeds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/reels.ts`
- `web_app/src/components/feed/BlockFeed.test.tsx`
- `web_app/src/components/feed/BlockFeed.tsx`
- `web_app/src/components/feed/Feed.test.tsx`
- `web_app/src/components/feed/Feed.tsx`
- `web_app/src/components/reels/BlockLevels.tsx`
- `web_app/src/components/reels/TownPills.tsx`
- `web_app/src/components/reels/useReels.ts`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/feed.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/home-decisions-first.md`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `8e551fba1893`.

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
