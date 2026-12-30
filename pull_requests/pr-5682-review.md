---
pr: 5682
branch: feat/5678-video-beside-transcript
title: "feat(web_app): the meeting video stays in view beside Summary and Transcript tabs"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 7f5e183351eaaa5154c306af1dcf2d0511e6475a
verdict: approve-with-nits
---

# Review of #5682

## Summary

The meeting player puts the video on the left with Summary and Transcript tabs beside it (video on top, tabs under it, on
a phone), so a reader sees the video jump when they press a line. It closes #5678, which the owner asked for today.

## Scope of Change

- `MeetingPlayer.tsx`: two-column layout, the shared `ui/tabs`, one new optional prop `link`.
- `useFollowRow.ts` (new): the transcript's list follows the video by scrolling itself, for captions and speaker turns.
- `MeetingDetail.tsx`, `MeetingByVideo.tsx`: the outer card and its second heading are gone; the block is wider on big
  screens. No API, table or data change.

## CI Status

Local: type check clean, eslint no errors, 59 tests passed. The required checks run on the pull request.

## Findings

### 🔴 Blocking

None.

### 🟡 Important

None in this change. Noticed on the same page and older than this change: the summary and the transcript can still show a
speaker's house number when the street has no street word. It gets its own issue, as a privacy bug.

### 🔵 Nits

- With the development build, a "On this page" link takes about half a second to change the tab on a transcript of 876
  lines. The whole list is drawn again each time, as before.
- Inside the Transcript tab the word "Transcript" is said twice, once on the tab and once above the search box.

## Neutrality and privacy

No new text about a measure, a candidate or a person. The picture shows board members at a public meeting.

## Verification

Opened `/meetings/82175` at 1440, 820 and 390 px, and `/decisions/d5aed7ba7fbdfba719087e535cf1042e` at 1440 and 390 px. The
video's top edge stayed at the same place after "On this page" links, both tabs, and pressing line 300, which played from
11:42 while the list followed. No sideways scroll and no page errors. `?t=1000` opened on the transcript at 16:33.
