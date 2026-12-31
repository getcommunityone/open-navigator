---
pr: 5740
issue: 5643
branch: feat/5643-reels-swipe-and-pager
title: "feat(reels): swipeable cards, up and down buttons, and topic and date menus on the Topic map (#5643)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: cabafa9bacd0544605bae1e31cf82fb1be799bac
verdict: approve-with-nits
---

# PR Review: swipeable Reels, and a Topic map narrowed by topic and date (#5643)

## Summary

Reels turns like cards: a drag, the wheel, the keys and two buttons beside the card all change the clip. The Topic map gets
menus for topic and date, and its totals come from the same count as its lists.

## Scope of Change

- API: `theme`, `since` and `kinds` on `GET /api/reels/overview`; `since` on `GET /api/reels`.
- Web: `ReelPager`, `ReelSwipe`, `useCardSwipe`, `AllFilter`, `useReelsOverview`, the Topic map and `ReelsPage`.
- Docs: `reels-design.md`.

## Findings

One independent review of the first commit. The fixes were checked by tests and in a browser, not by a second reviewer.

### 🔴 Blocking

None left. The review found one, now fixed:

- With a topic or a date chosen, pressing a town whose newest recording has no meeting page did nothing (324 of 326 towns for the past 30 days). It now opens that recording's page. Tested, and opened in a browser.

### 🟡 Worth fixing

Both fixed:

- In a short window (640 by 360) the wheel over the card and Page Down changed the clip, so the page could not be scrolled. Both now scroll, and Page Up and Page Down also scroll the meeting beside the card. Tested, and tried in a browser at that size.
- Nothing tested the gestures themselves. Tests now press, drag and lift a card, and turn the wheel: distances, a quick flick, the ends of the list, a press on a link, and one gesture for one clip.

### 🔵 Nits

- Fixed: a button at the end of the list kept no keyboard focus; the group label said "this meeting" when Map can show all of them; Officials could say "Choose a place" over an empty list; a picture showed a stranger's face.
- Left: when a computer is so busy that it delivers one wheel gesture with pauses longer than a fifth of a second, that gesture can move two clips. Seen once, with three browsers running on a loaded machine; not seen when run alone.

## Rules checked

- Neutral line on the page, no candidate or party wording, and real counts only: the overview's totals equalled the lists' totals in 8 combinations of topic and date.
- Following a town by dragging right says it turns on the weekly email before the finger lifts, and a quick sideways flick never does it.
- No private person is named in the change or shown in its pictures.
