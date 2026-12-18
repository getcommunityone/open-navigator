---
pr: 4559
branch: feat/4556-ticketmaster-public-venues
title: "feat(events): list Ticketmaster shows at public venues only (#4556)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 4e3df2d6d27633fcc1bfe56a53312ef665fa481d
verdict: approve
---

# PR Review: feat(events): list Ticketmaster shows at public venues only (#4556)

## Summary

Automated review (#648) for PR #4559 on `feat/4556-ticketmaster-public-venues`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/local_events.py`
- `dbt_project/contracts/local_event.odcs.yaml`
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
- `dbt_project/tests/assert_ticketmaster_served_only_at_government_run_venues.sql`
- `packages/ingestion/src/ingestion/ticketmaster/__init__.py`
- `packages/ingestion/src/ingestion/ticketmaster/bronze.py`
- `packages/ingestion/src/ingestion/ticketmaster/client.py`
- `packages/ingestion/src/ingestion/ticketmaster/discovery.py`
- `packages/ingestion/src/ingestion/ticketmaster/parse.py`
- `packages/ingestion/tests/fixtures/ticketmaster/events_page.json`
- `packages/ingestion/tests/test_ticketmaster_4556.py`
- `pull_requests/pr-4559-review.md`
- `tests/test_api_local_events_4223.py`
- `web_app/src/components/place/LocalEventList.test.tsx`
- `web_app/src/components/place/LocalEventList.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/eventCalendar.ts`
- `web_docs/docs/development/local-events.md`
- `web_docs/docs/development/ticketmaster-events.md`
- `web_docs/docs/development/venue-event-calendars.md`

## CI Status

See the PR checks on `4e3df2d6d276`.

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
