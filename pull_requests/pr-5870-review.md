---
pr: 5870
branch: feat/5864-around-you
title: "feat(web_app): what is around you, in My block (#5864)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: e6abdf30efaf1789abbee92c19bc072ce9af4d43
verdict: approve
---

# PR Review: feat(web_app): what is around you, in My block (#5864)

## Summary

Automated review (#648) for PR #5870 on `feat/5864-around-you`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/my_block.py`
- `pull_requests/assets/5864/desktop.png`
- `pull_requests/assets/5864/phone.png`
- `tests/test_api_my_block_5848.py`
- `web_app/src/components/block/AroundMap.tsx`
- `web_app/src/components/block/AroundYou.test.tsx`
- `web_app/src/components/block/AroundYou.tsx`
- `web_app/src/components/feed/BlockFeed.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/aroundPopup.ts`
- `web_app/src/pages/NearHomePage.tsx`
- `web_app/src/pages/ReelsPage.test.tsx`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/aroundYou.test.ts`
- `web_app/src/utils/aroundYou.ts`
- `web_docs/docs/development/my-block-around-you.md`

## CI Status

See the PR checks on `e6abdf30efaf`.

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
