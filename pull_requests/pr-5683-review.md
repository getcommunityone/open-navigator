---
pr: 5683
branch: fix/5679-player-docks-on-scroll
title: "fix(web_app): Watch plays the page's own video, and a popup moves aside when you scroll"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 80a887f7ccb48824a633c638bc2b6507593e37e4
verdict: approve
---

# PR 5683 review

## Summary
Watch plays the video already on the page instead of a second copy over it. Where a page has no video to use, the popup moves to the bottom-left corner once the reader scrolls.

## Scope of Change
- `MeetingVideoContext.tsx`, `MeetingPlayer.tsx` (hands itself over to the context), a small `lib/recordingPopup.ts`, one test file and one doc page. Meeting, decision and Open Publica pages use them. No route, table or API changes.

## Checks
- Built on #5682, which keeps the page's video in view. Checked in a browser at 1400 by 800 and 390 by 844: after Watch there is one video, it is playing, no popup is drawn, and it is still in view 300 pixels further down.
- The popup alone was checked before that at both sizes: it shrinks on scroll, enlarges, and shrinks again, with the same player element throughout.
- The popup closes before the page's player starts, so two copies never play at once.
- The page's player takes itself back when it leaves the page, so a closed "Watch & verify" falls back to the popup.

## Findings
- Blocking: none.
- Fixed: the first pictures showed residents' street addresses from the page's summary. They are cropped now. The page itself is #5559.
- Nit: Watch pressed again after pausing starts from the item's moment, not from where the reader paused, as the popup did.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
