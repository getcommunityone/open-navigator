---
pr: 3163
branch: feat/3112-survey-map-option
title: "feat(maps): Survey option on the topic map Compare menu (CDC PLACES by county, Census Pulse by state)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: c02df865ee358897823b30126850e2f66b4720aa
verdict: approve
---

# PR Review: feat(maps): Survey option on the topic map Compare menu (CDC PLACES by county, Census Pulse by state)

## Summary

Automated review (#648) for PR #3163 on `feat/3112-survey-map-option`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/topic_survey.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/survey_area_estimate.odcs.yaml`
- `dbt_project/contracts/survey_measure.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_survey_area_estimate.yml`
- `dbt_project/models/marts/_schema_survey_measure.yml`
- `dbt_project/models/marts/survey_area_estimate.sql`
- `dbt_project/models/marts/survey_measure.sql`
- `dbt_project/models/staging/_sources_survey.yml`
- `dbt_project/models/staging/stg_cdc_places_county.sql`
- `dbt_project/models/staging/stg_census_pulse_state.sql`
- `dbt_project/seeds/_schema_survey_measure_seed.yml`
- `dbt_project/seeds/survey_measure_seed.csv`
- `packages/ingestion/src/ingestion/cdc/__init__.py`
- `packages/ingestion/src/ingestion/cdc/places.py`
- `packages/ingestion/src/ingestion/census/household_pulse.py`
- `packages/ingestion/tests/test_cdc_places_3112.py`
- `packages/ingestion/tests/test_census_household_pulse_3112.py`
- `tests/test_api_topic_survey.py`
- `web_app/.gitignore`
- `web_app/src/api/topics.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/StoryStatesMap.tsx`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/topicMapProps.tsx`
- `web_app/src/components/stance/CompareMenu.test.tsx`
- `web_app/src/components/stance/CompareMenu.tsx`
- `web_app/src/components/stance/HowCalculated.tsx`
- `web_app/src/components/stance/StoryScreenView.tsx`
- `web_app/src/components/stance/SurveyMap.test.tsx`
- `web_app/src/components/stance/SurveyMap.tsx`
- `web_app/src/components/stance/surveyMap.ts`
- `web_app/src/hooks/useTopicReading.tsx`
- `web_app/src/pages/TopicStory.tsx`
- `web_docs/docs/development/topic-map-survey-layer.md`

## CI Status

See the PR checks on `c02df865ee35`.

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
