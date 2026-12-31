---
pr: 5876
issue: 5835
branch: feat/5835-meeting-breakdown
title: "feat(meetings): share of the meeting by topic and speaker, with topics that filter the page"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 295d8185c6d979c6cdd6dc0b5fafc1b3d8606538
verdict: approve-with-nits
---

# PR 5876: feat(meetings): share of the meeting by topic and speaker, with topics that filter the page

## Summary

A meeting's page gets one card near its top: Open Publica's share of the conversation for each topic, and each speaker's
share of the timed speaking. A topic is a button that filters the page's decisions and transcript to the lines that use the
topic's own words. The Open Publica meeting page gets the topics. Every figure comes from the record or is counted from it,
and a part with nothing on record isn't drawn. Nothing blocks a merge. Verdict: approve with nits.

## Scope of Change

- 21 files: `web_app` (card, topic filter, shared transcript reading, tests), one page in `web_docs`, two pictures.
- No change to the API, the warehouse or `packages/`.
- Range reviewed: `origin/main` (cfa4f9b34) to d3d955fc2.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None in this pull request. One follow-up:

- **Overlap with #5838 (open).** Both change `web_app/src/pages/MeetingDetail.tsx` and
  `web_app/src/components/record/MeetingDecisions.tsx`. #5838 adds more decisions to the list. The second to merge must
  check that a pressed topic also filters those, and that the count in the line under the topics is still the count in the
  list.

### 🔵 Nits

- `MeetingBreakdown.tsx`: the box that holds the speakers' place has a usual height (260 px on a phone, 210 px on a
  computer). The real part ran from 94 to 334 px in five meetings. With the turns held back and then let through, the page
  below moved by 22, 54 and -142 px on a phone, and by -8, 44 and -116 px on a computer.
- `MeetingPlayer.tsx`: when the transcript can't be read, the player shows only "Open on YouTube", without saying why. The
  line under the topics does say it, but only when a topic is pressed.
- A topic is found by the words of its name. "Procedural" or "Community Engagement" are seldom said aloud, so pressing them
  often shows the whole meeting, with a line that says why.
- Who spoke, and in what role, was worked out by a computer. The ⓘ says so. A meeting with one row, always 100%, shows no
  speaker part.
- `SpeakerTurnTranscript.tsx`: the transcript's search box is under 44 px high. It was before this change.
- The tests draw the pages as fixed HTML. The press itself, the scroll of the topic row and the links to the matches were
  checked in a browser, not in an automated test.

## Rules checked

| Rule | Pass? | Notes |
|---|---|---|
| Secrets | Yes | The commit hook's scan passed; none seen in the diff |
| No fabricated data | Yes | Shares are Open Publica's, or timed from the turns; no fallback numbers; names in tests are test data |
| Privacy | Yes | Names only as the API serves them; voice labels never shown; the card says how much is left out for privacy |
| Pictures | Yes | No person's name is readable in either |
| Neutral words | Yes | Only "spoke", "mention" and "showing"; the neutral line is on both pages (added here to the Open Publica page) |
| Trends as shares | Yes | Shares within one meeting; no comparison across places or dates |
| Numbers match | Yes | The line under the topics and the lists count the same lines, with tests |
| Title and colour key | Yes | Both parts are drawn in `ChartFrame`, each with an ⓘ |
| Phone | Yes | 375 px: no sideways scroll, 44 px touch areas in the card |
| Docs | Yes | `web_docs/docs/development/meeting-breakdown.md` |
| Tests | Yes | 162 tests passed in 13 files; after the last edit, the 3 page test files again (28 passed), `tsc` with no errors, eslint with no errors |
| Conventional Commits, issue first | Yes | Every commit names #5835 |
