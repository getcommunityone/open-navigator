---
pr: 4559
branch: feat/4556-ticketmaster-public-venues
title: "feat(events): list Ticketmaster shows at public venues only (#4556)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 150466ad68dec9ee707fe0251939972607d86166
verdict: request-changes
---

# PR Review: feat(events): list Ticketmaster shows at public venues only (#4556)

## Summary

Automated review (#648) for PR #4559 on `feat/4556-ticketmaster-public-venues`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/local_events.py`
- `dbt_project/contracts/local_event.odcs.yaml`
- `dbt_project/macros/ticketmaster_name_key.sql`
- `dbt_project/models/marts/_schema_local_event.yml`
- `dbt_project/models/marts/_schema_ticketmaster.yml`
- `dbt_project/models/marts/local_event.sql`
- `dbt_project/models/marts/public_venue_ticketmaster.sql`
- `dbt_project/models/marts/ticketmaster_event.sql`
- `dbt_project/models/staging/_schema_stg_ticketmaster.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_ticketmaster_event.sql`
- `dbt_project/models/staging/stg_ticketmaster_venue.sql`
- `dbt_project/seeds/_schema_public_venue_ticketmaster_seed.yml`
- `dbt_project/seeds/public_venue_ticketmaster_seed.csv`
- `dbt_project/tests/assert_local_event_ticketmaster_only_public_venues.sql`
- `packages/ingestion/src/ingestion/ticketmaster/__init__.py`
- `packages/ingestion/src/ingestion/ticketmaster/bronze.py`
- `packages/ingestion/src/ingestion/ticketmaster/client.py`
- `packages/ingestion/src/ingestion/ticketmaster/discovery.py`
- `packages/ingestion/src/ingestion/ticketmaster/parse.py`
- `packages/ingestion/tests/fixtures/ticketmaster/events_page.json`
- `packages/ingestion/tests/test_ticketmaster_4556.py`
- `tests/test_api_local_events_4223.py`
- `web_app/src/components/place/LocalEventList.test.tsx`
- `web_app/src/components/place/LocalEventList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/eventCalendar.ts`
- `web_docs/docs/development/local-events.md`
- `web_docs/docs/development/ticketmaster-events.md`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `150466ad68de`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
