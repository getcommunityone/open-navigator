---
pr: 6122
branch: feat/6121-near-home-map-home-miles
title: "feat(near-home): a readable block map with your home on it, distances, and 1, 10 or 25 miles (#6121)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 36817392e0f1fb570683a7f1b8f6f7b254f80bbb
verdict: approve
---

# PR Review: feat(near-home): a readable block map with your home on it, distances, and 1, 10 or 25 miles (#6121)

## Summary

Automated review (#648) for PR #6122 on `feat/6121-near-home-map-home-miles`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/near_home.py`
- `tests/test_api_near_home_4216.py`
- `tests/test_near_home_find_6107.py`
- `web_app/src/components/block/AroundMap.tsx`
- `web_app/src/components/block/AroundYou.tsx`
- `web_app/src/components/block/FoundBlocks.test.tsx`
- `web_app/src/components/block/FoundBlocks.tsx`
- `web_app/src/components/block/FoundMap.tsx`
- `web_app/src/components/block/foundColors.ts`
- `web_app/src/components/block/homePin.ts`
- `web_app/src/components/feed/BlockFeed.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/aroundPopup.ts`
- `web_app/src/pages/NearHomePage.test.tsx`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/utils/aroundYou.ts`
- `web_app/src/utils/cornerPicture.ts`
- `web_app/src/utils/savedHome.test.ts`
- `web_app/src/utils/savedHome.ts`
- `web_docs/docs/development/my-block-around-you.md`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `36817392e0f1`.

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
