---
pr: 4603
branch: feat/4571-every-upcoming-meeting
title: "feat(meetings): every posted upcoming meeting on a place's Coming up list (#4571)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 9a5bf358d88deaddaf3337bfa1137160946b4309
verdict: approve
---

# PR Review: feat(meetings): every posted upcoming meeting on a place's Coming up list (#4571)

## Summary

Automated review (#648) for PR #4603 on `feat/4571-every-upcoming-meeting`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meeting_calendar.py`
- `api/routes/town_upcoming_meetings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/upcoming_meeting.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_upcoming_meeting.yml`
- `dbt_project/models/marts/upcoming_meeting.sql`
- `dbt_project/selectors.yml`
- `tests/test_api_meeting_calendar.py`
- `tests/test_api_town_upcoming_meetings_4400.py`
- `web_app/src/api/townUpcomingMeetings.ts`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/upcoming-meetings.md`

## CI Status

See the PR checks on `9a5bf358d88d`.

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
