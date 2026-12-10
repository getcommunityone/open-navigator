---
pr: 3039
branch: feat/3036-topic-map-date-window
title: "feat(map): topic maps count a period, the past three months by default (#3036)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 2a89e9e04afe99ee002a7804bc58e21c6b6cf3c4
verdict: approve
---

# PR Review: feat(map): topic maps count a period, the past three months by default (#3036)

## Summary

Automated review (#648) for PR #3039 on `feat/3036-topic-map-date-window`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_unit_readings.py`
- `api/routes/topic_unit_readings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_meeting_reading.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_topic_meeting_reading.yml`
- `dbt_project/models/marts/topic_meeting_reading.sql`
- `dbt_project/tests/assert_topic_meeting_reading_adds_up_to_places.sql`
- `tests/test_api_topic_unit_readings.py`
- `web_app/src/api/dataCenters.ts`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/TopicCountyMap.tsx`
- `web_app/src/components/stance/UnitReadingNotes.tsx`
- `web_app/src/components/stance/WindowSwitch.tsx`
- `web_app/src/components/stance/mapWindow.test.ts`
- `web_app/src/components/stance/mapWindow.ts`
- `web_app/src/components/stance/positionPlaces.test.tsx`
- `web_app/src/components/stance/unitReadingPlaces.test.ts`
- `web_app/src/components/stance/unitReadingPlaces.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/utils/chartInsight.test.ts`
- `web_app/src/utils/chartInsight.ts`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/topic-unit-readings.md`

## CI Status

See the PR checks on `2a89e9e04afe`.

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
