---
pr: 5583
branch: feat/5569-record-top
title: "feat(web_app): a decision's and a meeting's page open with the picture, the result, Save, Share and Follow"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 93e23d89eca1361624c89c0b6cdbb0668fe1467a
verdict: approve-with-nits
---

# PR Review: feat(web_app): a decision's and a meeting's page open with the picture, the result, Save, Share and Follow

## Summary

Automated review (#648) for PR #5583 on `feat/5569-record-top`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/record_place.py`
- `api/routes/decisions.py`
- `api/routes/meetings.py`
- `tests/test_api_meeting_by_video_headline.py`
- `tests/test_api_meeting_summary.py`
- `tests/test_api_record_top_5569.py`
- `tests/test_privacy_redaction_api.py`
- `web_app/src/components/AnalysisProvenance.tsx`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingVideoContext.tsx`
- `web_app/src/components/OpenPublicaPanel.tsx`
- `web_app/src/components/bills/MeetingBillLinks.tsx`
- `web_app/src/components/place/LatestMeetingsList.tsx`
- `web_app/src/components/record/AlsoDecided.tsx`
- `web_app/src/components/record/MeetingDecisions.tsx`
- `web_app/src/components/record/MomentWords.tsx`
- `web_app/src/components/record/MoreMeetings.tsx`
- `web_app/src/components/record/OnThisPage.tsx`
- `web_app/src/components/record/RecordResult.tsx`
- `web_app/src/components/record/RecordSource.tsx`
- `web_app/src/components/record/RecordTop.tsx`
- `web_app/src/components/record/RecordTrail.tsx`
- `web_app/src/components/record/ShareRecord.tsx`
- `web_app/src/components/record/momentWords.ts`
- `web_app/src/components/record/record.test.tsx`
- `web_app/src/components/record/recordText.ts`
- `web_app/src/components/record/recordTrail.test.tsx`
- `web_app/src/components/record/useRecordPicture.tsx`
- `web_app/src/components/settings/SavedDecisions.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/savedDecisions.test.ts`
- `web_app/src/lib/savedDecisions.ts`
- `web_app/src/lib/transcriptMatch.ts`
- `web_app/src/pages/DecisionDetail.test.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/MeetingByVideo.test.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- …and 3 more

## CI Status

See the PR checks on `93e23d89eca1`.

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

**approve-with-nits**
