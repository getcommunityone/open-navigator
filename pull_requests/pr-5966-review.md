---
pr: 5966
issue: 5965
branch: feat/5965-block-picker
title: "feat(web_app): find your Census block on a map after a ZIP code"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 8c3c46fd09e91dc499f9060c35c1355083a3db0e
verdict: approve-with-nits
---

# PR Review: feat(web_app): find your Census block on a map after a ZIP code

This replaces the automated heuristic review of the same pull request (#648).

## What I checked

- A second reader reviewed the diff and asked for changes. The findings and their fixes are listed here.
- `vitest run` on the four test files that cover the change, after the fixes: 24 tests passed. `npx tsc --noEmit` and
  `eslint` on the changed files: clean.
- A phone-sized browser on the local site, with stand-in block shapes: a tap named the block; after a drag the new area's
  blocks were drawn; a keyboard could choose a block; "This is my block" moved the focus to the answer; a new ZIP code
  forgot the tapped block; ZIP code 35402 said it has no map area; "Use my location" closed the map; no page errors.

## Found by the second reader, now fixed

- 🔴 A tapped block stayed, with its button, after the reader changed the ZIP code.
- 🔴 After a drag, new blocks were not drawn when the new area held as many as the old one.
- 🟡 "Use my location" left the ZIP code's map open.
- 🟡 The page's privacy line did not say what a ZIP code now sends, and to whom.
- 🟡 The map could paint over the phone's bottom navigation.
- 🟡 A keyboard or screen reader user could not choose a block.
- 🟡 A ZIP code with no Census area showed nothing, and "Try again" had no button.
- 🟡 After a pick there was little to show anything had happened.
- 🔵 A comment about zoom levels, the follow box's words after a map pick, and the note under the zoom buttons.

## Privacy

After a ZIP code is looked up, the reader's browser asks the Census Bureau where it is and for the blocks on screen, and
OpenStreetMap for the street pictures. The page and `privacy-and-data-ethics.md` say so. No street address is asked for,
a tap sends nothing, and the point sent to us is the block's own, used once and not stored.

## 🔴 Blocking

None left.

## 🟡 Should fix

None left.

## Nits

- On a phone the answer to "Look up" now sits below the map. The map comes first because finding the block is what was
  asked for.
- The tests cannot press the map (no DOM test library), so the two blocking fixes were checked in a browser only.

## Not checked

- A real phone.

## Verdict

**approve-with-nits**
