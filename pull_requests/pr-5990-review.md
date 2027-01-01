---
pr: 5990
issue: 5988
branch: feat/5988-portal-reels
title: "feat(reels): clips from council videos on a city's own meeting portal (#5988)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (own work, second pass on the built data)
head_sha: 4d5ee8fce2a4261623b10ae578a2d4e27ae7b685
verdict: approve
---

# PR Review: clips from council videos on a city's own meeting portal

## Summary

Reels took only YouTube and Open Publica recordings. Stockbridge, GA keeps its videos as files on its CivicClerk portal, so its
41 transcribed council meetings could not make a clip. They now go through the same rules.

## Checked on the local build

- Stockbridge has **24 topic clips from 19 meetings**, January 2025 to December 2026, each on its own minute. All 24 were read: each is about its topic.
- 65 of 65 data tests pass on the five tables. Topic clips from other sources: no rule changed for them.
- A clip that follows a speaker's spoken address starts after it, and its captions show "First L." and "(address removed)".
- The city's file answers a request for any part of it, so a browser can start in the middle.
- The fall in decision clips (2,242 to 297) seen in the same build is #5991, already on main, not this change.

## Findings

### 🔴 Blocking

None.

### 🟡 Fixed during review

- The first version looked through 520,000 portal meetings once per minute and would have run for hours. `portal` and `portal_copy`
  are now built once; the step takes 8 minutes, inside its usual 5 to 9.
- `test_screen_reel_minutes_sql_5743.py` shares the fixture and needed the new safe recording.

### 🔵 Nits

- `/meetings/platform/:id` links to the recording instead of playing it. The page that shows who said what is being built separately.

## Privacy and neutrality

Same youth, home address, own story, strong language and school rules, and the portal's own body name joins the school check. Nothing is
downloaded or re-hosted.

## Verdict

**approve**
