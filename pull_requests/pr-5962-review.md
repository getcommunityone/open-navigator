---
pr: 5962
issue: 5900
branch: feat/5900-reels-next-clip
title: "feat(web_app): Reels play on by themselves and swipe by meeting"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 531d1317bb3cf76aa34e2cdbe2617a0deca240da
verdict: approve-with-nits
---

# PR Review: feat(web_app): Reels play on by themselves and swipe by meeting

This replaces the automated heuristic review of the same pull request (#648).

## What I checked

- A second reader reviewed the whole diff and asked for changes. The findings and their fixes are listed here.
- `npm run test:changed` after the fixes: 43 files, 732 tests passed. `npx tsc --noEmit`: clean, also after merging `main`.
- A stand-in player in a phone-sized browser at 360x640, 375x667 and 390x844: the next clip of a meeting started by itself,
  another meeting started after about 2 seconds, "Stay here" held, one player was made for the whole list.
- "My block" on the local site at 360 and 390 px wide: the three tabs fit and it opens the look-up.

## Found by the second reader, now fixed

- 🔴 Next, and playing on, could bounce between two clips of one meeting.
- 🟡 Topic clips of a meeting were skipped.
- 🟡 A list narrowed to followed topics could play clips its label didn't name.
- 🟡 "Meeting before" could bounce between two meetings.
- 🟡 Arrow keys moved the list while the reader was using the video or a slider.
- 🟡 The keyboard could not stop the countdown, and "Stay here" moved the other buttons when it went.
- 🟡 YouTube's own captions stayed off after ours ended.
- 🔵 Long clips are said in minutes; one doc line and the page's header comment were out of date.

## Also in this pull request

"My block" shows on Reels for every reader, signed in or not (owner, 31 December 2026). A signed-out reader with one town
now has two pills, "My block" and the town, with the town's pressed: the pressed pill is the scope label. Where a town has
no clips yet, "My block" stands beside the word "Everywhere".

## 🔴 Blocking

None.

## 🟡 Should fix

None left.

## Nits

- The end box's change is not announced to a screen reader (no live region).
- "Keep watching this meeting", Back 15 and Forward 15 play on with no end, so a reader can go past the point where playing
  on by itself stops, including into a moment held out of the clips because it may show a young person. It is the
  government's own public recording, which the meeting page plays whole, the reader chooses it, and our captions stop at
  the clip's end.

## Not checked

- Real YouTube on a real phone: whether it starts the next video by itself in the same player, and the 15-second buttons.

## Verdict

**approve-with-nits**
