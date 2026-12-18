---
pr: 4375
branch: feat/4223-events-tab
title: "feat(places): an Events tab on a town's pages, from hosts' own calendars (#4223)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 821e1a339e7a55ae182a59932fb78a888fbc823b
verdict: approve
---

# PR Review: feat(places): an Events tab on a town's pages, from hosts' own calendars (#4223)

## Summary

Automated review (#648) for PR #4375 on `feat/4223-events-tab`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/local_events.py`
- `dbt_project/contracts/local_event.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_local_event.yml`
- `dbt_project/models/marts/local_event.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/test_api_local_events_4223.py`
- `web_app/src/App.tsx`
- `web_app/src/api/localEvents.ts`
- `web_app/src/components/place/LocalEventList.tsx`
- `web_app/src/hooks/usePlaceEvents.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/Events.test.tsx`
- `web_app/src/pages/Events.tsx`
- `web_app/src/pages/town/TownEvents.tsx`
- `web_app/src/pages/town/TownFrontPage.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/localEvents.ts`
- `web_app/src/utils/townPaths.ts`
- `web_docs/docs/development/local-events.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/venue-event-calendars.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `821e1a339e7a`.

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
