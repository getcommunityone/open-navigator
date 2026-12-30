---
pr: 5612
branch: feat/5593-follow-kept-undo
title: "feat(follow): a follow pressed before sign-in is kept, and every follow can be undone"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: f09cb4784
verdict: approve-with-nits
---

# PR Review: a follow is kept through sign-in, with Undo

## Summary

A reader who presses Follow before signing in comes back to the same page with the follow done. Every follow says what it turned on and has Undo.

| Before sign-in: says what Follow turns on | After: what happened, and Undo |
|---|---|
| ![sign-in box](assets/5612/sign-in-box-computer.png) | ![Following, with Undo](assets/5612/following-undo-phone.png) |

## Scope of Change

The Follow buttons on Home, Reels, stories, decision pages and the town page, the sign-in box, one notice with Undo, tests and docs. The Reels
page is joined with #5611, which it builds on.

## CI Status

All required checks passed on the commit before the join with #5611. They run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None left. The independent reviewer found one and fixed it: Undo could leave a town's weekly email on.

### 🟡 Should fix (Important)

None left. Four were found and fixed, with tests.

### 🔵 Nit (Minor)

- Someone who already follows a town with its email off reads the same words as someone new.
- After sign-in the reader lands at the top of Home, not at the card they pressed.
- At 320 by 568 px, a story's bottom bar covers part of the "Pick your town" box.

## Neutrality, privacy and content safety

- Each Follow button says it turns on the weekly email or the alerts before the press.
- The follow waiting for sign-in stays in the reader's own browser tab for 15 minutes at most, holds only what they chose to follow, and is used once.
- No email address is asked for before a town is known.

## Verification

- 811 and then 647 related web tests passed in review; 220 passed after the join with #5611. Types and lint are clean.
- Used in a browser at 320, 390 and 1440 px with a made-up signed-in reader.
- Not checked: a real sign-in through Google, Facebook or GitHub. No password was typed.
