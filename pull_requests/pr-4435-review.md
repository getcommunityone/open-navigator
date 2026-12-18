---
pr: 4435
branch: feat/4426-city-calendar-filter
title: "feat(events): read the city's whole LivePlay calendar, keeping only events a resident can go to (#4426)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 90a8ad6ecf6ec56a645df5d95027b2546ad74687
verdict: approve
---

# PR Review: feat(events): read the city's whole LivePlay calendar, keeping only events a resident can go to (#4426)

## Summary

Automated review (#648) for PR #4435 on `feat/4426-city-calendar-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/local_events.py`
- `dbt_project/models/marts/_schema_city_event.yml`
- `dbt_project/models/marts/city_event.sql`
- `dbt_project/models/marts/city_event_calendar.sql`
- `dbt_project/models/marts/local_event.sql`
- `dbt_project/models/staging/_schema_stg_city_event.yml`
- `dbt_project/models/staging/stg_city_event.sql`
- `dbt_project/seeds/_schema_city_event_calendar_seed.yml`
- `dbt_project/seeds/city_event_calendar_seed.csv`
- `packages/scrapers/src/scrapers/venues/city_calendar.py`
- `packages/scrapers/tests/fixtures/venues/liveplay_calendar_widget.html`
- `packages/scrapers/tests/test_city_calendar_4397.py`
- `pull_requests/pr-4435-review.md`
- `tests/test_api_local_events_4223.py`
- `web_app/src/components/place/LocalEventList.test.tsx`
- `web_app/src/components/place/LocalEventList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/eventCalendar.test.ts`
- `web_docs/docs/development/city-event-calendars.md`
- `web_docs/docs/development/local-events.md`

## CI Status

See the PR checks on `90a8ad6ecf6e`.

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
