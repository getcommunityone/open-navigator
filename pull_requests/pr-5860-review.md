---
pr: 5860
issue: 5834
branch: fix/5834-reels-search-desktop
title: "fix(reels): search uses the whole page on a computer, starting on the reader's own town"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 432f094e83d64117492d5c77dcb33701168f18c1
verdict: approve-with-nits
---

# PR 5860: Reels search uses the whole page on a computer

## Summary
The search was a phone column on every screen. From 1024 px it is a list of the reader's towns and all topics beside a grid of picture cards. It opens on the reader's own town, and a press filters in place.

## Scope of Change
`ReelSearch`, `MomentRow`, `ReelStill`, `ReelSwipe`, `ReelsStrip`, one helper for the Internet Archive's stills, `ReelsPage` (the column's width and what it hands the search), tests and `reels-design.md`. No API change.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- A clip whose YouTube video was removed still shows, with no picture (#5785).
- Topic counts are of every town, and the heading says "from everywhere". A town's own topics would need the overview for that town.

## Rules checked
- Numbers match: a town's count comes from the overview and equals its list's total (163 in both for Tuscaloosa).
- Scope label: the heading over the clips names the choice that is on, with its count.
- Stills: only `https://archive.org/download/<item>/` addresses become a still; a test covers a look-alike host.
- Accessibility: choices are buttons with `aria-pressed`, at least 44 px high; the list says "clips" to a screen reader. Nothing scrolls sideways at 390 and 1440 px.
- 255 related web tests and the type check pass. Pictures looked at on both sizes.
