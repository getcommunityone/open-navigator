---
pr: 3016
branch: feat/3006-al-data-center-unit-readings
title: "feat(data-centers): Alabama data center map from passage units read by Jev (role, side, question)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 9b0a3c9359fcb193a2301909ff92439a458ea328
verdict: approve-with-nits
---

# PR Review: feat(data-centers): Alabama data center map from passage units read by Jev (role, side, question)

## Summary

Automated review (#648) for PR #3016 on `feat/3006-al-data-center-unit-readings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/data_center_unit_readings.py`
- `dbt_project/contracts/data_center_place_reading.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_data_center_reading.yml`
- `dbt_project/models/intermediate/int_data_center_reading__meeting.sql`
- `dbt_project/models/intermediate/int_meeting_comment__turns.sql`
- `dbt_project/models/marts/_schema_data_center_place_reading.yml`
- `dbt_project/models/marts/_schema_data_center_unit_reading.yml`
- `dbt_project/models/marts/_schema_meeting_speaker_intro.yml`
- `dbt_project/models/marts/data_center_place_reading.sql`
- `dbt_project/models/marts/data_center_unit_reading.sql`
- `dbt_project/models/marts/meeting_passage_speaker.sql`
- `dbt_project/models/marts/meeting_speaker_intro.sql`
- `dbt_project/models/staging/_schema_stg_meeting_reading.yml`
- `dbt_project/models/staging/_schema_stg_meeting_speaker_intro.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_jev__meeting_unit_reading.sql`
- `dbt_project/models/staging/stg_meeting_reading__meeting.sql`
- `dbt_project/models/staging/stg_meeting_reading__unit.sql`
- `dbt_project/seeds/_schema_unit_reading_gate.yml`
- `dbt_project/seeds/unit_reading_gate.csv`
- `dbt_project/tests/assert_data_center_place_reading_adds_up.sql`
- `packages/ingestion/src/ingestion/meetings/reading_units.py`
- `packages/ingestion/src/ingestion/youtube/speaker_intros.py`
- `packages/ingestion/tests/test_reading_units.py`
- `packages/ingestion/tests/test_speaker_intros.py`
- `packages/llm/src/llm/typesafe/unit_reading.py`
- `packages/llm/tests/test_unit_reading.py`
- `tests/test_api_data_center_unit_readings.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/UnitReadingNotes.tsx`
- `web_app/src/components/stance/positionPlaces.test.tsx`
- `web_app/src/components/stance/unitReadingPlaces.test.ts`
- `web_app/src/components/stance/unitReadingPlaces.ts`
- `web_app/src/lib/api.types.ts`
- …and 2 more

## CI Status

See the PR checks on `9b0a3c9359fc`.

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
