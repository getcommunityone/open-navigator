---
pr: 5792
branch: feat/5780-civicplus-calendars
title: "feat(venues): CivicPlus calendars give in-person meetings their time and place, and city events (#5780)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 17f065e7f74d0c24749c36f4c7df9b3303de4f3d
verdict: approve
---

# PR Review: feat(venues): CivicPlus calendars give in-person meetings their time and place, and city events (#5780)

## Summary

Automated review (#648) for PR #5792 on `feat/5780-civicplus-calendars`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/upcoming_meeting.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_city_event_address.sql`
- `dbt_project/macros/upcoming_meeting_body_key.sql`
- `dbt_project/models/intermediate/_schema_int_city_calendar.yml`
- `dbt_project/models/intermediate/int_city_calendar_meeting.sql`
- `dbt_project/models/intermediate/int_city_event_calendar.sql`
- `dbt_project/models/marts/_schema_city_event.yml`
- `dbt_project/models/marts/_schema_upcoming_meeting.yml`
- `dbt_project/models/marts/city_event.sql`
- `dbt_project/models/marts/city_event_calendar.sql`
- `dbt_project/models/marts/upcoming_meeting.sql`
- `dbt_project/models/staging/_schema_stg_city_event.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_city_event.sql`
- `packages/scrapers/src/scrapers/venues/civicplus_calendar.py`
- `packages/scrapers/tests/test_civicplus_calendar_5780.py`
- `tests/db/test_platform_meeting_key_5716.py`
- `web_docs/docs/development/city-event-calendars.md`
- `web_docs/docs/development/upcoming-meetings.md`

## CI Status

See the PR checks on `17f065e7f74d`.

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
