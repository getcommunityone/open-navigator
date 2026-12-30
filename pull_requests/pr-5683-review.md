---
pr: 5683
branch: fix/5679-player-docks-on-scroll
title: "fix(web_app): a playing recording moves out of the way when the reader scrolls"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: f9c8f7b626064d4c0e7ccf4937ab3f645e5871ab
verdict: approve
---

# PR 5683 review

## Summary
An open recording moves to the bottom-left corner once the page scrolls, and keeps playing.

## Scope of Change
- `MeetingVideoContext.tsx`, a small `lib/recordingPopup.ts`, one test file and one doc page. Decision and meeting pages use it. No route, table or API changes.

## Checks
- Before and after at 1400 by 800 and 390 by 844, in `pull_requests/assets/5683/`. The player element is the same one after the move, so it doesn't restart.
- The scroll listener is there only while a large video is open, and is passive.
- The small size is 384 by 216, over YouTube's 200 by 200 minimum.
- The Back button stays clear on a computer.

## Findings
- Blocking: none.
- Nit: on a phone the small player covers the bottom 260 pixels until it is closed.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
