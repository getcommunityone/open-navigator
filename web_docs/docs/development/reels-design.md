---
title: Reels
description: Short clips of public meetings, with swipe to follow a topic or skip (held for owner review).
---

# Reels

Issue [#5431](https://github.com/getcommunityone/open-navigator/issues/5431). Asked for by the owner on 26 December 2026.
**Held for the owner's review.**

## What a reel is

- A moment where a topic came up (`GET /api/topics/{id}/meetings`, `start_seconds` and the matched passage).
- It ends where a recorded speaker turn ends (`GET /api/meetings/{id}/turns`), 15 to 60 seconds later. A longer stretch is
  cut at a minute.
- No recorded end, no reel. Nothing is estimated.
- YouTube's own player plays it with `start` and `end`. No video is downloaded or re-hosted, and nothing covers the player.

## Privacy

- A school meeting is never a reel.
- A turn whose words the privacy filter held back stops the clip before it, or removes the reel.
- Captions are the served text, which already shortens residents' names.
- The video is the government's public recording, shown as the record shows it.

## Controls

| Gesture | Button | Effect |
|---|---|---|
| Swipe right | Check | Follows the topic (turns on its alerts); signed out, asks to sign in |
| Swipe left | X | Skips the clip for this visit |
| Swipe up / down | Arrow keys | Next / previous clip |

A swipe starts above or below the video, not on the player.

## Known limits

- The decision moments the AI summaries point to aren't served yet: [#5432](https://github.com/getcommunityone/open-navigator/issues/5432).
- Only meetings with speaker turns can be reels.
- Each topic lists its 12 newest meetings, and a transcript is fetched per clip.
- How it works is in the account menu on phones, so the bottom bar holds five items.
