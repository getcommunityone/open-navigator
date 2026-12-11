---
pr: 3114
branch: feat/3090-meeting-page-summary
title: "feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 4cd39e857c928d7c46505359bb5f0f7c97518833
verdict: approve
---

# PR Review: feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)

## Summary

Automated review (#648) for PR #3114 on `feat/3090-meeting-page-summary`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `tests/test_api_meeting_summary.py`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingSummarySection.test.tsx`
- `web_app/src/components/MeetingSummarySection.tsx`
- `web_app/src/components/OpenPublicaPanel.tsx`
- `web_app/src/pages/MeetingByVideo.test.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_docs/docs/development/meeting-headline-links.md`

## CI Status

See the PR checks on `4cd39e857c92`.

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
