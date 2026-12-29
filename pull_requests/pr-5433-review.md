---
pr: 5433
branch: feat/5431-reels
title: "feat(web_app): Reels, short clips of meeting moments with swipe to follow or skip"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: authoring agent (frontend specialist), self-review; no separate reviewer
head_sha: d6653e95beb48906b85f0b348ed2db06c583a215
verdict: approve-with-nits
---

# PR Review: Reels

**Held for owner review: do not merge until the owner says so.** Stacked on #5430; merge that first.

## Summary
`/reels` plays 15 to 60 second stretches of public meeting video through YouTube's player. Frontend and one doc page.
Unit tests, typecheck, both builds and the axe walk passed locally; CI is green on the PR.

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. Clips need a recorded start and end. School meetings are excluded and held-back turns end or remove a clip.
Not seen against real data.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- School meetings are excluded by matching words in the meeting's title and place. A meeting where a student speaks
  under another body's name would not be caught. The server-side clip list (#5432) should apply the rule on the data.
### 🔵 Nits / suggestions (Minor)
- `components/reels/useReels.ts`: one whole transcript is fetched per clip (#5432).
