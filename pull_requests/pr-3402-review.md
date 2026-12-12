---
pr: 3402
branch: feat/3399-meeting-popup
title: "feat(home): the hovered meeting opens as a popup beside the pointer, with Summary, Transcript and Watch video buttons"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: ab26f3af5623735c2ebdd0deaec375bdfdf92bc7
verdict: approve
---

# PR Review: feat(home): the hovered meeting opens as a popup beside the pointer, with Summary, Transcript and Watch video buttons

## Summary

Automated review (#648) for PR #3402 on `feat/3399-meeting-popup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
- `pull_requests/pr-3402-review.md`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingSummarySection.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MapQuoteControls.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/meetingPopup.test.tsx`
- `web_app/src/components/home/meetingPopupLinks.ts`
- `web_app/src/components/stance/QuoteCard.css`
- `web_app/src/hooks/useScrollToHash.ts`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `ab26f3af5623`.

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
