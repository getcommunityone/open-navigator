---
pr: 4946
branch: feat/4934-meeting-participation-instructions
title: "feat(meetings): add participation instructions, written comments, notice PDF parser, and social links (#4934)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: ef53691d518b6c13e7d8e71ecabfc4149792ef12
verdict: approve
---

# PR Review: feat(meetings): add participation instructions, written comments, notice PDF parser, and social links (#4934)

## Summary

Automated review (#648) for PR #4946 on `feat/4934-meeting-participation-instructions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/town_upcoming_meetings.py`
- `dbt_project/models/marts/_schema_meeting_participation.yml`
- `dbt_project/models/marts/meeting_participation.sql`
- `dbt_project/seeds/_schema_meeting_participation_curated.yml`
- `dbt_project/seeds/meeting_participation_curated.csv`
- `packages/mcp-server/src/navigator_mcp/server.py`
- `packages/mcp-server/src/navigator_mcp/tools.py`
- `packages/mcp-server/tests/test_meeting_participation.py`
- `packages/scrapers/src/scrapers/platforms/participation_instructions.py`
- `packages/scrapers/tests/test_participation_instructions.py`
- `pull_requests/pr-4946-review.md`
- `tests/test_api_meeting_participation.py`
- `tests/test_api_town_upcoming_meetings_4400.py`
- `web_app/src/api/townUpcomingMeetings.ts`
- `web_app/src/components/place/TownComingUp.test.tsx`
- `web_app/src/components/place/TownComingUp.tsx`

## CI Status

See the PR checks on `ef53691d518b`.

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
