---
pr: 3029
branch: feat/3025-al-topic-unit-readings
title: "feat(topics): Alabama unit readings for six more topics, with a topic gate (#3025)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 7c16aa1c93f611d4b5119caeda6921c07125a899
verdict: approve
---

# PR Review: feat(topics): Alabama unit readings for six more topics, with a topic gate (#3025)

## Summary

Automated review (#648) for PR #3029 on `feat/3025-al-topic-unit-readings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/data_center_unit_readings.py`
- `api/routes/topic_unit_readings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_reading.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_topic_reading.yml`
- `dbt_project/models/intermediate/int_data_center_reading__meeting.sql`
- `dbt_project/models/intermediate/int_topic_reading__meeting.sql`
- `dbt_project/models/intermediate/int_topic_reading__passage.sql`
- `dbt_project/models/intermediate/int_topic_reading__topic.sql`
- `dbt_project/models/marts/_schema_topic_place_reading.yml`
- `dbt_project/models/marts/_schema_topic_unit_reading.yml`
- `dbt_project/models/marts/data_center_place_reading.sql`
- `dbt_project/models/marts/data_center_unit_reading.sql`
- `dbt_project/models/marts/topic_place_reading.sql`
- `dbt_project/models/marts/topic_unit_reading.sql`
- `dbt_project/models/staging/_schema_stg_meeting_reading.yml`
- `dbt_project/models/staging/stg_jev__meeting_unit_reading.sql`
- `dbt_project/seeds/_schema_unit_reading_gate.yml`
- `dbt_project/seeds/_schema_unit_reading_scope.yml`
- `dbt_project/seeds/unit_reading_scope.csv`
- `packages/ingestion/src/ingestion/meetings/reading_units.py`
- `packages/ingestion/tests/test_reading_units.py`
- `packages/llm/src/llm/typesafe/unit_reading.py`
- `packages/llm/tests/test_unit_reading.py`
- `tests/test_api_topic_unit_readings.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/UnitReadingNotes.tsx`
- `web_app/src/components/stance/unitReadingPlaces.ts`
- `web_app/src/components/stance/unitReadingTopics.test.ts`
- `web_app/src/components/stance/unitReadingTopics.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-unit-readings.md`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/topic-unit-readings.md`

## CI Status

See the PR checks on `7c16aa1c93f6`.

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
