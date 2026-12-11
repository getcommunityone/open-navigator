---
pr: 3081
branch: fix/3057-home-hover-card
title: "fix(home): hover card leads with the meeting, shows the speaker's role, and switches without re-rendering the map"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions bot, then coordinator (read the QuoteCard video switch, resolved the merge with #3065, ran tests)
head_sha: 3a88e1cf58738838d2c62c51d2612a3ce41e0c96
verdict: approve-with-nits
---

# PR Review: fix(home): hover card leads with the meeting, shows the speaker's role, and switches without re-rendering the map

## Summary

Automated review (#648) for PR #3081 on `fix/3057-home-hover-card`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/quoteForTile.test.ts`
- `web_app/src/components/home/quoteForTile.ts`
- `web_app/src/components/stance/CountyMeetingPager.tsx`
- `web_app/src/components/stance/QuoteCard.test.tsx`
- `web_app/src/components/stance/QuoteCard.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/StoryDotMap.tsx`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/guides/data-stories-changes/2026-12-10-3057-hover-card-leads-with-the-meeting.md`

## CI Status

See the PR checks on `3a88e1cf5873`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)
- Coordinator: the in-place video switch (`loadVideoById` over postMessage) needs `enablejsapi=1`. `youtubeHoverEmbedUrl` sets it. The switch waits 400 ms after the frame loads, and before then a change still takes a new iframe. It isn't verified in a real browser: headless Chromium gets YouTube's bot check. The owner is asked to check two YouTube-backed states locally.
- Coordinator: `StoryCountyMap` dropped the 800 ms hold when moving between counties. The hold when leaving the map stays. If the card now drops while the pointer travels to it, restore the hold keyed to the hovered county (#1715).
- Coordinator: merged origin/main (#3065, #2979, date once). The map card now reads "place · meeting (title) · date" with the date shown once. The #2979 test's order assertion was updated to match. 696 tests pass, and `tsc` is clean.


None from automated heuristics.

## Verdict

**approve**
