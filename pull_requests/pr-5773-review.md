---
pr: 5773
issue: 5771
branch: feat/5771-topic-card-photos
title: "feat(web_app): Home's topic cards show real public meetings, not AI illustrations"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: Claude Opus 5.6 (self-review)
head_sha: 05155ab321705027eef39df05ea1a6377162b4cb
verdict: approve-with-nits
---

## Summary
The three live topic cards on Home show stills of real public meetings where the topic came up, with the places named under them.

![Home on a phone and a computer](assets/5773/topic-cards.png)

## Scope of Change
`HomeTalking.tsx`, its test, the new `topicStills.ts`, and `home-decisions-first.md`.

## Findings
- 🔴 None.
- 🟡 The stills are loaded from YouTube. If a government removes a recording, its card shows YouTube's grey stand-in until another is picked.
- 🔵 The picture card at the top is still an AI illustration, credited on it.
- 🔵 A picture of a meeting says less about the topic than a drawing of a camera did. The topic's name and question sit beside it.

## Rules checked
- Each recording is listed under its topic by our own reels data, checked on 2026-12-30.
- People: officials at their table in a public meeting. No resident is the subject and no one is named.
- Neutral: the pictures show no side, sign or slogan.
- `tsc --noEmit` exits 0; 616 related tests pass.
