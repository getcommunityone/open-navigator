---
pr: 3074
branch: fix/3069-meeting-headline-internal
title: "fix(web): a meeting headline opens our meeting page, video on top and summary below"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: bf6f0a944a3cacbb9a4a377144a3452035ab5e80
verdict: approve
---

# PR Review: fix(web): a meeting headline opens our meeting page, video on top and summary below

## Summary

Automated review (#648) for PR #3074 on `fix/3069-meeting-headline-internal`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/pr-3069/home-drill-desktop.png`
- `pull_requests/assets/pr-3069/home-drill-phone.png`
- `pull_requests/assets/pr-3069/meeting-desktop.png`
- `pull_requests/assets/pr-3069/meeting-phone.png`
- `web_app/src/App.tsx`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/components/home/TopicCompaniesPanel.tsx`
- `web_app/src/components/stance/CountyMeetingPager.tsx`
- `web_app/src/components/stance/KpiDrill.test.tsx`
- `web_app/src/components/stance/KpiDrill.tsx`
- `web_app/src/components/stance/LocalActionsTracker.tsx`
- `web_app/src/components/stance/OutcomesChain.tsx`
- `web_app/src/components/stance/SidesBlock.tsx`
- `web_app/src/components/stance/TimelineChart.tsx`
- `web_app/src/components/stance/TopicRecordCards.tsx`
- `web_app/src/lib/meetingHref.test.ts`
- `web_app/src/lib/meetingHref.ts`
- `web_app/src/pages/BodyDetail.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_app/src/utils/whatsNewCard.ts`
- `web_docs/docs/development/meeting-headline-links.md`

## CI Status

See the PR checks on `bf6f0a944a3c`.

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
