---
pr: 5768
issue: 5764
branch: feat/5764-home-picture-cards
title: "feat(web_app): Home asks a question with a picture for each topic, and the town page's actions take two rows on a phone"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (self-review)
head_sha: 31659b9ae7dc212c9f8abc10de677849135351fb
verdict: approve-with-nits
---

## Summary
Home for a reader with no town gets topic cards with a question and a picture, and Reels and Maps tiles. The town page's phone actions take
two rows under the "One email a week" line. No API or data change.

![Home on a phone, its tiles, the town page and Home on a computer](assets/5768/home-and-town.png)

## Scope of Change
`HomeHero`, `HomeTalking`, `HomeTiles`, `HomeV9`, `WeeklyStrip`, `TownLinks`, `TownLayout`, their tests, and `home-decisions-first.md`.

## Findings
- 🔴 None.
- 🟡 The topic pictures are AI illustrations, credited under the cards. Both graders marked them down. Real meeting photos are the next change.
- 🔵 On a phone, Save and Map come before "Make this my town" on screen but after it for the keyboard.
- 🔵 The Reels tile's fixed picture is loaded from YouTube. If the city removes the recording, the tile falls back to its plain dark green.

## Rules checked
- Neutral words: every question asks how towns decide, never whether they should. The neutral line stays on the page.
- No made-up figures: the counts come from the API as before.
- Pictures: officials at a public meeting's table, from the city's own recording. No one is named.
- One email button on each page. Other readers' Home is unchanged, and the order test covers it.
- 637 related tests pass.
