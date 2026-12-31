---
pr: 5936
branch: feat/5889-agenda-items-on-next-meetings
title: "feat(meetings): coming meetings say what is on the agenda (#5889)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 7ffa5d743f6a9b90fe9980870d13c56ebc6b40a9
verdict: approve
---

# PR Review: feat(meetings): coming meetings say what is on the agenda (#5889)

## Summary

Automated review (#648) for PR #5936 on `feat/5889-agenda-items-on-next-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/next_meetings.py`
- `api/routes/town_upcoming_meetings.py`
- `api/routes/upcoming_meetings.py`
- `dbt_project/contracts/upcoming_meeting.odcs.yaml`
- `dbt_project/macros/postgres__safe_cast.sql`
- `dbt_project/macros/upcoming_meeting_plain_board.sql`
- `dbt_project/models/marts/_schema_upcoming_meeting.yml`
- `dbt_project/models/marts/upcoming_meeting.sql`
- `packages/core-lib/src/core_lib/privacy/name_shapes.py`
- `packages/core-lib/tests/test_name_shapes_5889.py`
- `packages/scrapers/src/scrapers/platforms/agenda_items.py`
- `packages/scrapers/tests/test_agenda_items_5814.py`
- `pull_requests/assets/5889/next-meetings-card.png`
- `tests/test_api_meeting_about_5889.py`
- `tests/test_api_meetings_page_5596.py`
- `tests/test_api_next_meetings_5566.py`
- `tests/test_api_town_upcoming_meetings_4400.py`
- `web_app/src/components/feed/NextMeetings.test.tsx`
- `web_app/src/components/feed/NextMeetings.tsx`
- `web_app/src/components/meetings/ComingUp.tsx`
- `web_app/src/components/place/AgendaItems.test.tsx`
- `web_app/src/components/place/AgendaItems.tsx`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingsPage.test.tsx`
- `web_app/src/utils/topicUpcoming.test.ts`
- `web_app/src/utils/topicUpcoming.ts`
- `web_docs/docs/development/upcoming-meetings.md`

## CI Status

See the PR checks on `7ffa5d743f6a`.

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
