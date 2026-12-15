---
pr: 3715
branch: feat/2602-video-page-ai-summary
title: "feat(meetings): the video page shows the light AI summary of a recording with no meeting page"
author: claude (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: fdd84e88
verdict: approve
---

# PR Review: feat(meetings): the video page shows the light AI summary of a recording with no meeting page

## Summary

Closes #2602. The in-site viewer and `meetingPageHref` (never off-site) shipped in #3069/#3090; this PR adds the one
missing piece, the light AI summary on `/meetings/video/:videoId` for a recording with no meeting page. Written by the
coordinator from the diff and verified with tests; small, two-layer change.

## Scope of Change

- `api/routes/meetings.py`: `MeetingByVideo` extends `HeadlineFields`; with no meeting page, `meeting_headline` and
  the recording's place (`recent_transcribed_meeting`) are looked up, best effort; 200 with the headline, else 404 as before.
- `web_app/src/pages/MeetingByVideo.tsx`: Summary section with `HeadlineSummary` (labelled "AI summary").
- `web_app/src/lib/api.types.ts`: regenerated (also carries the `/api/admin/cache-version` route already on main).
- Tests: `tests/test_api_meeting_by_video_headline.py` (5), `MeetingByVideo.test.tsx` (+1).
- Docs: `web_docs/docs/development/meeting-headline-links.md`.

## CI Status

Locally: pytest 5 passed (and 458 meeting/video/headline tests, after a fix so the by-video answer omits unset headline fields, which the first CI run caught); vitest 7 passed; `tsc --noEmit` clean; ruff on the new test clean (`meetings.py` has the
same 40 pre-existing findings as on main, none new). Required checks are read on the head commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. Test strings stay in tests; with no headline the page still says "No summary yet".
- Personal data / privacy: the headline is AI text, redacted through `redact_response` with the recording's state and
  jurisdiction, so the school-board rules apply; a test checks an address is removed and the place is passed.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### Verified behaviour
- A meeting page still wins: no headline query runs when `event_meeting` holds the recording (tested).
- `meetingRedirectPath` is unchanged: a 200 with `event_meeting_id: null` and the same `video_id` stays on the page.
- A missing `meeting_headline` or `recent_transcribed_meeting` relation degrades to 404 or default redaction, never 500.

## Nits
- None.
