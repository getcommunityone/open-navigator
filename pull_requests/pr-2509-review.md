---
pr: 2509
issue: 1252
branch: fix/1252-finger-tap-no-hover-card
title: "fix(stories): a finger tap on a hover-capable device is a touch on the story maps"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: claude-code (/pr-review, nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(stories): a finger tap on a hover-capable device is a touch on the story maps

## Summary

On a hover-capable device (touch laptop, iPad with a trackpad), a finger tap on a story map used to open the hover card
through the tap's emulated `mouseenter`, and a county click pinned it. The maps now record each press's pointer type
(`useFingerPress`, `onPointerDownCapture` on the wrapper) and ignore hover, and pin nothing, for 800 ms after a finger or
pen press. A mouse press clears that state.

## Rubric

- **Issue first / branch / PR body:** #1252 has all four parts; the branch is `fix/1252-...`; the body says `Closes #1252`.
- **Owner decisions:** the issue's original "first tap shows the card" was superseded by #1277 (no card on touch) and by
  the 2026-12-07 decision recorded on the issue (no map click opens a story). The PR follows those and says so.
- **Scope:** `StoryStatesMap` and `StoryCountyMap`. Every box and town-circle hover goes through the gated `boxActs.enter`
  and `enterCounty`, and both click pins go through `touchNow()`. Phone behaviour (`isTouchOnly()`) is unchanged.
- **Tests:** 5 new tests fail on `origin/main` and pass here. Full vitest: 249 files and 2,022 tests. `tsc` is clean.
- **Docs:** a dated "Changed 8 Dec 2026" note in `guides/data-stories.md`.
- **No data, API, privacy or secrets changes.**

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- **No real finger tap was run in a browser** (vitest here has no DOM). The browser check for a hybrid device was carried
  to #2336, which is blocked by the live API outage (#2371). That's the one Done-when line of #1252 this PR doesn't meet.
- **A pen counts as a finger.** Some pens can hover (a Surface pen), and they now get no hover card. This matches
  `UnitMatrixChart`'s existing `isFinger` rule. If pen users ask for hover cards, drop `'pen'` from `isFingerPointer`.
- **The 800 ms window is time-based.** A mouse hover within 800 ms of a finger tap, with no mouse press in between, is
  ignored. That's unlikely in practice, and any mouse press clears it.

## Verdict

**approve-with-nits**
