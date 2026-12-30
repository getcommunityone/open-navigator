---
pr: 5627
branch: fix/5626-black-video
title: "fix(web_app): a meeting opened at a cited moment shows its picture and plays (#5626)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: the commit this file is in
verdict: approve-with-nits
---

# PR Review: a meeting opened at a cited moment shows its picture and plays (#5626)

## Summary

The page moved an unstarted YouTube player to the cited second. react-player paused it straight after, before its first frame, and it stayed black. The player is now built with the start time and is moved only once it plays.

## Scope of Change

`MeetingPlayer.tsx`, `MeetingVideoContext.tsx`, two small helpers in `lib/youtubeEmbed.ts` and a new test file. No route, field or data change.

## CI Status

The first push failed Frontend Build: the new test asked for `jsdom`, which isn't installed. It is rewritten without a browser. See the PR checks for this commit.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- A decision's page builds the player before its item is found, so its first play may show 0:00 for a moment before it moves.

## Neutrality and privacy

No words, names or data change.

## Verification

- `/meetings/82178?t=33` on the local site: black before, and the picture with a play button after.
- 5 new tests pass, with the player's 4 and `youtubeEmbed`'s 10.
- Not checked: playback itself. The test browser can't play YouTube video.
