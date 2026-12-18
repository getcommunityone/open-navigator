---
pr: 4293
branch: feat/4284-report-a-mistake
title: "feat(web_app): report a mistake on a summary, transcript, decision, page or chat answer"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: b3a1ad0773d89e61fc3f9b7dbda6a009442c5ff9
verdict: approve
---

# PR Review: feat(web_app): report a mistake on a summary, transcript, decision, page or chat answer

## Summary

Automated review (#648) for PR #4293 on `feat/4284-report-a-mistake`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `api/data_version.py`
- `api/main.py`
- `api/models.py`
- `api/routes/chat_meetings.py`
- `api/routes/reports.py`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`
- `packages/hosting/scripts/neon/migrations/131_error_report.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `pull_requests/pr-4293-review.md`
- `tests/test_api_reports_4284.py`
- `web_app/src/api/reports.ts`
- `web_app/src/components/MeetingPlayer.tsx`
- `web_app/src/components/MeetingSummarySection.tsx`
- `web_app/src/components/OpenPublicaTranscript.tsx`
- `web_app/src/components/ReportMistake.test.tsx`
- `web_app/src/components/ReportMistake.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/meeting-chat/MeetingChatRuntime.tsx`
- `web_app/src/components/meeting-chat/MeetingChatThread.tsx`
- `web_app/src/lib/analytics.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_docs/docs/development/admin-data-database-security.md`
- `web_docs/docs/development/analytics-events.md`
- `web_docs/docs/development/reader-reports.md`
- `web_docs/docs/development/site-map.md`

## CI Status

See the PR checks on `b3a1ad0773d8`.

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
