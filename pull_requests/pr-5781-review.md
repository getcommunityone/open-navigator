---
pr: 5781
issue: 5775
branch: fix/5775-reels-own-towns-first
title: "fix(web_app): Reels plays your towns' clips before clips from elsewhere on your topics (#5775)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (author of the change)
head_sha: 4dcccc129ab3adffb8bf5aeada1d070d865f63df
verdict: approve
---

## Summary

The reader's own Reels list took one clip from each followed place and topic in turn. A topic's clips come from every town, so clips from elsewhere came up among a reader's own towns' clips. Places now play first, then topics.

## Scope of Change

- `useReels.ts`: `useOwnList` joins the places' pages and, once their last page is in, the topics' pages.
- `ReelsPage.test.tsx`: three cases (order, no topic clip while the town has more, topics when towns have none).
- `reels-design.md`: the address table says the new order.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- When a town's first page can't be loaded, the topics' clips play. That is the same as before, and the page still reports the failure.

## Rules checked

- A shown clip never moves: topics are only added after the places' last page.
- The count stays hidden when a topic is in the list, since the two lists can share a clip.
- No new data, claim or wording on screen. Docs changed with the code.
- 248 Reels tests pass and `npx tsc --noEmit` is clean, run locally on the changed files only.
