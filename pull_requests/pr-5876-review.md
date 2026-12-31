---
pr: 5876
branch: feat/5835-meeting-breakdown
title: "feat(meetings): share of the meeting by topic and speaker, with topics that filter the page (#5835)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 6704d8b503bd5303f8140f26590c2f4f279c3583
verdict: approve
---

# PR Review: feat(meetings): share of the meeting by topic and speaker, with topics that filter the page (#5835)

## Summary

Automated review (#648) for PR #5876 on `feat/5835-meeting-breakdown`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/5835/desktop.png`
- `pull_requests/assets/5835/phone.png`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingSummarySection.test.tsx`
- `web_app/src/components/MeetingSummarySection.tsx`
- `web_app/src/components/OpenPublicaTranscript.tsx`
- `web_app/src/components/SpeakerTurnTranscript.tsx`
- `web_app/src/components/meeting/MeetingBreakdown.tsx`
- `web_app/src/components/meeting/TopicFilter.tsx`
- `web_app/src/components/record/MeetingDecisions.tsx`
- `web_app/src/components/record/OnThisPage.tsx`
- `web_app/src/hooks/useMeetingWords.ts`
- `web_app/src/hooks/useTopicLines.ts`
- `web_app/src/lib/meetingBreakdown.test.ts`
- `web_app/src/lib/meetingBreakdown.ts`
- `web_app/src/lib/topicWords.test.ts`
- `web_app/src/lib/topicWords.ts`
- `web_app/src/pages/MeetingDetail.topic.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_docs/docs/development/meeting-breakdown.md`

## CI Status

See the PR checks on `6704d8b503bd`.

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
