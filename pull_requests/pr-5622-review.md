---
pr: 5622
branch: feat/5590-reels-whole-meeting
title: "feat(reels): the whole meeting beside the clip on a computer, and the topic and what was decided on every clip (#5590)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 8bf0a4933a4d2b1f525381f53bbe957544815e2b
verdict: approve
---

# PR Review: feat(reels): the whole meeting beside the clip on a computer, and the topic and what was decided on every clip (#5590)

## Summary

Automated review (#648) for PR #5622 on `feat/5590-reels-whole-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/reel_map.py`
- `api/routes/reels.py`
- `tests/test_api_reels_5432.py`
- `tests/test_api_reels_summary_5590.py`
- `tests/test_privacy_redaction_api.py`
- `web_app/src/components/SaveDecisionButton.test.tsx`
- `web_app/src/components/reels/FromThisMeeting.tsx`
- `web_app/src/components/reels/MeetingPanel.tsx`
- `web_app/src/components/reels/MeetingTrack.tsx`
- `web_app/src/components/reels/ReelDetails.tsx`
- `web_app/src/components/reels/ReelStage.tsx`
- `web_app/src/components/reels/ReelsStrip.test.tsx`
- `web_app/src/components/reels/map/PlacesTab.tsx`
- `web_app/src/components/reels/map/TopicMap.tsx`
- `web_app/src/components/reels/map/mapColors.ts`
- `web_app/src/components/reels/useClipPlayer.ts`
- `web_app/src/components/reels/useMeetingMap.ts`
- `web_app/src/components/reels/wholeMeeting.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/ReelsPage.tsx`
- `web_app/src/utils/meetingTrack.test.ts`
- `web_app/src/utils/meetingTrack.ts`
- `web_app/src/utils/reels.test.ts`
- `web_app/src/utils/reels.ts`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `8bf0a4933a4d`.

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
