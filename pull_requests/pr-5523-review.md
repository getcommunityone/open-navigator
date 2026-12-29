---
pr: 5523
branch: feat/5520-reels-full-screen-card
title: "feat(reels): one full card per clip, with Previous, Details and Next (#5520)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude-opus-5-6 (author's session), with an independent Sonnet review of the code
verdict: approve-with-nits
---

# PR Review: one full card per clip on Reels (#5520)

## Summary

`/reels` shows one clip as one full card, after the ChatGPT prototype: the recording's still, a large headline, Prev,
Details and Next, and which clip this is. The tabs read My town and National. Nothing the page did before is lost.

## Scope of change

- `web_app/src/pages/ReelsPage.tsx`, `web_app/src/components/reels/` (`ReelStage`, new `ReelStill` and `ReelDetails`,
  `useReels`), `web_app/src/utils/reels.ts`, `web_app/src/components/PhoneNav.css`, and their tests.
- `web_docs/docs/development/reels-design.md`, `development/top-navigation-decision.md`, `guides/site-navigation.md`.
- No API, dbt or data change.

## Rules checked

- **No made-up data.** The number is the feed's own `total`. A value the record lacks is left out, and My town shows no
  number because its lists have no total.
- **Numbers match.** The total on the card and on Home's Watch Reels link come from the same request field.
- **Neutral.** The neutral line is on the page and in Details. The headline is marked "AI summary" on both.
- **Follow says it turns on the weekly email** before the press, on the card.
- **Third-party media.** The clips are the ones `GET /api/reels` already filtered (`api/content_safety.py`). No new source.
- **Docs with the change:** three pages updated here.

## Checks run

- Scoped `tsc`: exit 0. `eslint`: exit 0. Related tests and the seven guard tests: 165 passed, 0 failed; after the fixes
  below, the three Reels test files and the guards: 71 passed, 0 failed.
- Local browser at 390×844, 390×667, 320×568 and 1440×900, before and after Play: no page errors, no sideways scroll, and
  the player and the words never overlap.
- Four swipes, tap to play, arrow keys, Escape, a tap outside, focus back to Details, skip from the sheet.
- My town with no town, one town (signed out), and three towns with a stand-in account.
- axe on `/reels` with Details open: 0 findings.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

All four were found by the independent review and are fixed in this PR, each checked again in the browser:

- My town drew the reader's town first and changed the clip when their follows arrived. It now waits for both.
- A click on the words in Details moved the keyboard out of the sheet, so Escape stopped working.
- Prev did nothing after the last clip was skipped.
- A town lookup that failed read as "no town chosen".

### 🔵 Nit (Minor)

- With a long hint ("right to follow … (turns on its weekly email)") the swipe line takes two lines on a phone.
- The clip's topic, where in town the decision is, who took part and the meeting's other moments (the prototype's topic
  map) are not on the card yet. They get their own issue.

## Pictures

Before, after, and Details at 390 px: `pull_requests/assets/5523/reels-before-after-details.png`.
