---
pr: 5642
branch: fix/5637-reels-my-towns-first
title: "fix(web_app): Reels and Home open on the towns you follow, with no National tab for a reader with a town"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 4a55af1914d6c2422e0e103f6a7755aab9df0d6b
verdict: approve-with-nits
---

# PR 5642 review

## Summary
A reader with a town gets their own towns' clips on Reels and on Home's strip, and their own towns' decisions on Home, with no
National tab beside them. Everyone's list is one step away (the Reels search, or a link at the end of Home's list), reads
"Everywhere" and has a way back. A reader with no town keeps both tabs.

![Home](https://github.com/getcommunityone/open-navigator/blob/4a55af1914d6c2422e0e103f6a7755aab9df0d6b/pull_requests/assets/5642/home-computer.png?raw=true)
![The top row of Reels: a town's own list, then everyone's](https://github.com/getcommunityone/open-navigator/blob/4a55af1914d6c2422e0e103f6a7755aab9df0d6b/pull_requests/assets/5642/reels-top-row.png?raw=true)

## Scope of Change
- `ReelsPage`, `useReels`, `ReelSearch`, `utils/reels.ts`: which list opens, its words, and paging past 12 clips.
- `ReelsStrip`, `HomeTiles`: one shared reading (`useReelStrip`) for the strip's clips and the tile's count.
- `Feed`, `HomeV9`: the tabs only for a reader with no town.
- Docs: `site-navigation.md`, `reels-design.md`, `home-decisions-first.md`. No API or data change.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.

## Findings
### 🔴 Blocking
None.

### 🟡 Important
None.

### 🔵 Nits
- Home's quotes row still reads "National" to a reader with a town. The label is true: the quotes are from the whole country. Their
  town's quotes first is #5633.
- A reader's Reels list with a followed topic has no "1 of N": a place's clip can be a topic's too, so the lists can't be added up.
- A followed state adds no clips, since clips are filed under towns.

## Neutrality and privacy
No claim, rank or trend is made. The reader's town comes from this browser or their account, as before, and nothing new is
stored or sent. A failed load is never shown as "no clips".

## Verification
- 885 tests pass in the feed, home and Reels folders; 90 pass in the feed, Home and strip files after the last change to Home.
  `tsc --noEmit` exits 0.
- In a browser at 1440 and 390 wide as a Tuscaloosa reader: 1 of 106 on their list, 1 of 2,325 on everyone's, and back to 1 of 106.
  Home's strip and tile both say 106. No page errors.
- At 1440, a reader with no town has both tabs, and a reader whose town has no clips is told so.
