---
pr: 3599
branch: feat/3595-frame-cards
title: "feat(frames): problem statements, cause and moral evaluation per speaker, and For / Against cards"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 8261c87066015b917d7e86f1203c8030c3699264
verdict: approve-with-nits
---

# PR Review: feat(frames): problem statements, cause and moral evaluation per speaker, and For / Against cards

## Summary

Automated review (#648) for PR #3599 on `feat/3595-frame-cards`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/meeting_reading_side_reason.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_reason.odcs.yaml`
- `dbt_project/contracts/topic_place_reason_person.odcs.yaml`
- `dbt_project/contracts/topic_question.odcs.yaml`
- `dbt_project/contracts/topic_question_reason.odcs.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml`
- `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql`
- `dbt_project/models/marts/_schema_meeting_digest.yml`
- `dbt_project/models/marts/_schema_side_reasons.yml`
- `dbt_project/models/marts/_schema_topic_question.yml`
- `dbt_project/models/marts/meeting_digest_statement.sql`
- `dbt_project/models/marts/meeting_reading_side_reason.sql`
- `dbt_project/models/marts/topic_place_reason.sql`
- `dbt_project/models/marts/topic_place_reason_person.sql`
- `dbt_project/models/marts/topic_question.sql`
- `dbt_project/models/marts/topic_question_reason.sql`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_digest_statement.sql`
- `dbt_project/models/staging/meetings/stg_meeting_side_reason.sql`
- `dbt_project/seeds/_schema_side_reasons.yml`
- `dbt_project/seeds/curated_topics.csv`
- `dbt_project/seeds/policy_frame.csv`
- `dbt_project/seeds/schema.yml`
- `packages/llm/src/llm/claude/meeting_digest.py`
- `packages/llm/src/llm/claude/side_reasons.py`
- `packages/llm/src/llm/claude/tests/test_side_reasons.py`
- `packages/llm/tests/test_meeting_digest_3556.py`
- `prompts/meeting_digest.md`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SideReasons.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/sideReasons.test.tsx`
- `web_app/src/components/home/sideReasons.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/frame-analysis.md`
- …and 2 more

## CI Status

See the PR checks on `8261c8706601`.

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
