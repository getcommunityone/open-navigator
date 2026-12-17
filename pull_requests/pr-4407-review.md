---
pr: 4407
branch: feat/4397-liveplay-city-events
title: "feat(events): read the City of Tuscaloosa's LivePlay calendar and start a city calendar registry"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: d7c319b1769c835a83e80020e8f24d055d60ded1
verdict: approve
---

# PR Review: feat(events): read the City of Tuscaloosa's LivePlay calendar and start a city calendar registry

## Summary

Automated review (#648) for PR #4407 on `feat/4397-liveplay-city-events`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/local_events.py`
- `dbt_project/contracts/local_event.odcs.yaml`
- `dbt_project/models/marts/_schema_city_event.yml`
- `dbt_project/models/marts/_schema_local_event.yml`
- `dbt_project/models/marts/city_event.sql`
- `dbt_project/models/marts/city_event_calendar.sql`
- `dbt_project/models/marts/local_event.sql`
- `dbt_project/models/staging/_schema_stg_city_event.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_city_event.sql`
- `dbt_project/seeds/_schema_city_event_calendar_seed.yml`
- `dbt_project/seeds/city_event_calendar_seed.csv`
- `packages/scrapers/src/scrapers/venues/city_calendar.py`
- `packages/scrapers/tests/fixtures/venues/liveplay_city_events.html`
- `packages/scrapers/tests/test_city_calendar_4397.py`
- `tests/test_api_local_events_4223.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/city-event-calendars.md`
- `web_docs/docs/development/local-events.md`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `d7c319b1769c`.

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
