---
pr: 5697
branch: feat/5636-block-streets-label
title: "feat(privacy): name a home's block by its streets, or its tract by its part of town"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 100ea1c10be0a3d4df37113c163e331310103259
verdict: approve-with-nits
---

# PR Review: feat(privacy): name a home's block by its streets, or its tract by its part of town

## Summary

Automated review (#648) for PR #5697 on `feat/5636-block-streets-label`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/home_places.py`
- `api/home_words.py`
- `api/routes/alerts.py`
- `api/routes/decisions.py`
- `api/routes/near_home.py`
- `api/routes/reel_map.py`
- `dbt_project/contracts/decision_place_label.odcs.yaml`
- `dbt_project/contracts/event_decision_home.odcs.yaml`
- `dbt_project/contracts/event_place_geocoded.odcs.yaml`
- `dbt_project/macros/home_area_name.sql`
- `dbt_project/macros/served_home_area.sql`
- `dbt_project/models/intermediate/_int_census__home_area.yml`
- `dbt_project/models/intermediate/int_census__home_area.sql`
- `dbt_project/models/marts/_schema_decision_context.yml`
- `dbt_project/models/marts/_schema_event_place_geocoded.yml`
- `dbt_project/models/marts/_schema_event_place_home.yml`
- `dbt_project/models/marts/event_decision_home.sql`
- `dbt_project/models/marts/event_place_home.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/core-lib/src/core_lib/notify/editions.py`
- `packages/core-lib/src/core_lib/privacy/home_area.py`
- `packages/core-lib/tests/test_home_area_words_5560.py`
- `packages/ingestion/src/ingestion/census/block_streets.py`
- `packages/ingestion/src/ingestion/geocode/census_batch.py`
- `packages/ingestion/src/ingestion/geocode/home_tracts.py`
- `packages/ingestion/tests/test_home_address_tracts_5560.py`
- `packages/ingestion/tests/test_home_block_names_5636.py`
- `packages/llm/src/llm/mentions/referenced/nightly.py`
- `packages/llm/tests/test_meeting_places_5463.py`
- `tests/db/test_weekly_email_db.py`
- `tests/test_api_home_words_5560.py`
- `tests/test_seo.py`
- `web_app/src/components/feed/posts.test.ts`
- `web_app/src/components/feed/posts.ts`
- `web_app/src/components/place/townFrontPage.test.tsx`
- `web_app/src/components/record/record.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/DecisionsMapPage.test.tsx`
- `web_app/src/pages/DecisionsMapPage.tsx`
- `web_app/src/utils/decisionPins.test.ts`
- …and 4 more

## CI Status

See the PR checks on `100ea1c10be0`.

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

**approve-with-nits**
