---
pr: 3589
branch: feat/3566-side-reasons
title: "feat(topics): show why people were for or against a question (#3566)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 9169cfbee62064176aaa853c07cf2bae970728c7
verdict: approve-with-nits
---

# PR Review: feat(topics): show why people were for or against a question (#3566)

## Summary

Automated review (#648) for PR #3589 on `feat/3566-side-reasons`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/meeting_reading_side_reason.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_reason.odcs.yaml`
- `dbt_project/contracts/topic_question.odcs.yaml`
- `dbt_project/contracts/topic_question_reason.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_digest.yml`
- `dbt_project/models/marts/_schema_side_reasons.yml`
- `dbt_project/models/marts/_schema_topic_question.yml`
- `dbt_project/models/marts/meeting_digest_statement.sql`
- `dbt_project/models/marts/meeting_reading_side_reason.sql`
- `dbt_project/models/marts/topic_place_reason.sql`
- `dbt_project/models/marts/topic_question_reason.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_side_reason.sql`
- `dbt_project/seeds/_schema_argument_reason.yml`
- `dbt_project/seeds/_schema_side_reasons.yml`
- `dbt_project/seeds/question_reason.csv`
- `dbt_project/seeds/reason_family.csv`
- `packages/llm/src/llm/claude/load_side_reasons.py`
- `packages/llm/src/llm/claude/meeting_digest.py`
- `packages/llm/src/llm/claude/side_reasons.py`
- `packages/llm/src/llm/claude/side_reasons_agreement.py`
- `packages/llm/src/llm/claude/side_reasons_check_set.tsv`
- `packages/llm/src/llm/claude/tests/test_side_reasons.py`
- `packages/llm/tests/test_meeting_digest_3556.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/chart/toneColors.ts`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/MapQuoteControls.tsx`
- `web_app/src/components/home/SideReasons.tsx`
- `web_app/src/components/home/SidesKpiRow.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/readingKey.test.ts`
- `web_app/src/components/home/readingKey.ts`
- `web_app/src/components/home/sideReasons.test.tsx`
- `web_app/src/components/home/sideReasons.ts`
- …and 14 more

## CI Status

See the PR checks on `9169cfbee620`.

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
