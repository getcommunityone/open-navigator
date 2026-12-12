---
pr: 3402
branch: feat/3399-meeting-popup
title: "feat(home): the hovered meeting opens as a popup beside the pointer, with Summary, Transcript and Watch video buttons"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: ec6479bac8497a77f51a65d097de4b8cdfaad43f
verdict: approve
---

# PR Review: feat(home): the hovered meeting opens as a popup beside the pointer, with Summary, Transcript and Watch video buttons

## Summary

Automated review (#648) for PR #3402 on `feat/3399-meeting-popup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `AGENTS.md`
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

See the PR checks on `ec6479bac849`.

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

## Agent review, 2026-12-12

Verdict: **approve-with-nits**.

- Screenshots at 1366×768 and 1500×950 (Jefferson County, data centers, AL): the popup is fully on screen beside the pointer. It shows the video, the quote ("John M.", as served), the role and position chips, Previous and Next, and the Summary, Transcript and Watch video buttons. The numbers card and its KPI rows are untouched.
- The buttons link to real routes (`/meetings/video/<id>#summary`, `#transcript`, `?t=`). With no recording they are disabled, with the reason in words. No placeholder data. Speaker names stay as served.
- AGENTS.md: the dated owner line now says it supersedes the earlier quote-card placement bullet, so the rules don't contradict each other.
- CI: Frontend Build, Documentation Build, Backend Tests and API Types all pass. Locally, tsc and vitest pass (412 tests).

Nits (not blocking):
- The 1366×768 check ran as a script, not a committed Playwright spec. The vitest placement test covers the three viewport sizes.
- The phone bottom sheet is covered by a render test only. It has not been tapped in a real browser.
- The popup can cover counties next to the hovered one. The hovered county stays visible.
- The "Open the meeting at …" text link duplicates Watch video.
