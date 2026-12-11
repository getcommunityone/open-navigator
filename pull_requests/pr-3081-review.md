---
pr: 3081
branch: fix/3057-home-hover-card
title: "fix(home): hover card leads with the meeting, shows the speaker's role, and switches without re-rendering the map"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 3a88e1cf58738838d2c62c51d2612a3ce41e0c96
verdict: approve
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

None from automated heuristics.

## Verdict

**approve**
