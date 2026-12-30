---
pr: 5720
issue: 5713
branch: fix/5713-meeting-video-space
title: "fix(web_app): no empty space under the meeting video when the summary is long (#5713)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: bdd4a42176475a109285d3e8a4f05cb5be207ba4
verdict: approve-with-nits
---

# PR Review: no empty space under the meeting video (#5713)

## Summary

On a computer a long summary now scrolls in its own panel beside the video, and the Open Publica box sits under the video. On
`/meetings/82177` at 1410 px the empty space goes from 1,985 to 82 pixels.

## Scope of Change

`MeetingPlayer.tsx` (new slot `underVideo`, `belowVideo` renamed `summary`), `OpenPublicaPanel.tsx`, `useFollowRow.ts` (the panel's
height), `MeetingDetail.tsx`, `MeetingByVideo.tsx`, and tests. No API, data or route change.

## CI Status

Read from the pull request's checks before the merge.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- The summary panel is a stop for the Tab key even when a short summary doesn't scroll. One extra key press.
- "Bills mentioned" and the parts after it are still narrower than the video block. That was so before (#5678) and isn't in the issue.

## Neutrality and privacy

No wording changed. The picture in the pull request has the summary text blurred, because one line names a person. That line is
served by the page today and gets its own issue; this change doesn't add to it.

## Verification

- `vitest`: `MeetingPlayer`, `MeetingPlayer.start`, `MeetingDetail`, `MeetingByVideo` and the guard tests, 58 passed.
- By eye against the local API: `/meetings/82177` at 1410 and 390 px, and `/meetings/video/p8g5SZwqBlQ` (no transcript of ours) at 1410 px
  with Open Publica's transcript open. No sideways scrolling at either width.
- Every page that uses `MeetingPlayer` was checked for the renamed prop; only the meeting page passes it.
