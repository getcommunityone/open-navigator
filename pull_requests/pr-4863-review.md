---
pr: 4863
branch: feat/3036-topic-map-date-switch
title: "feat(map): add date window to question-readings via topic_meeting_reading (#3036)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 147fdb3f24097877d3deed9ea5194ba2b87fb97e
verdict: approve
---

# PR Review: feat(map): add date window to question-readings via topic_meeting_reading (#3036)

## Summary

Automated review (#648) for PR #4863 on `feat/3036-topic-map-date-switch`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_meeting_reading.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/topic_meeting_reading.sql`
- `dbt_project/tests/assert_topic_meeting_reading_matches_place_reading.sql`
- `tests/test_api_topic_question_readings.py`
- `tests/test_api_topic_question_readings_window_3036.py`
- `web_app/src/api/questionReadings.ts`
- `web_app/src/components/home/ReadsMenus.tsx`
- `web_app/src/components/home/ReadsSummary.tsx`
- `web_app/src/components/home/ReadsWindowSwitch.test.tsx`
- `web_app/src/components/home/ReadsWindowSwitch.tsx`
- `web_app/src/components/home/compareLayers.test.ts`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/hooks/useQuestionReads.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `147fdb3f2409`.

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
