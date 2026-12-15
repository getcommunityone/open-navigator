---
pr: 3454
branch: feat/3444-state-opinion-polls
title: "feat(surveys): state opinion polls on the data centers map, each state from its own poll"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: 1c15788f7619bab59613fad3b2129d2816b3910d
verdict: approve
---

# PR Review: feat(surveys): state opinion polls on the data centers map, each state from its own poll

## Summary

Automated review (#648) for PR #3454 on `feat/3444-state-opinion-polls`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_survey.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/survey_area_estimate.odcs.yaml`
- `dbt_project/macros/survey_poll_nulls.sql`
- `dbt_project/models/marts/_schema_survey_area_estimate.yml`
- `dbt_project/models/marts/survey_area_estimate.sql`
- `dbt_project/models/marts/survey_measure.sql`
- `dbt_project/seeds/_schema_state_opinion_poll.yml`
- `dbt_project/seeds/state_opinion_poll.csv`
- `dbt_project/seeds/survey_measure_seed.csv`
- `tests/test_api_topic_survey.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/stance/SurveyMap.test.tsx`
- `web_app/src/components/stance/SurveyMap.tsx`
- `web_app/src/components/stance/surveyMap.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/state-opinion-polls.md`
- `web_docs/docs/development/topic-map-survey-layer.md`

## CI Status

See the PR checks on `1c15788f7619`.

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
