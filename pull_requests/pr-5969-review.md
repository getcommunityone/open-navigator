---
pr: 5969
branch: feat/5967-official-reasons-and-scope
title: "feat(reasons): tag officials alongside residents and distinguish general topic questions from project decisions (#5967)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 93dea1be68b494e269b2a83c2129877b3cf48d77
verdict: approve
---

# PR Review: feat(reasons): tag officials alongside residents and distinguish general topic questions from project decisions (#5967)

## Summary

Automated review (#648) for PR #5969 on `feat/5967-official-reasons-and-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/topic_place_reason.odcs.yaml`
- `dbt_project/contracts/topic_place_reason_person.odcs.yaml`
- `dbt_project/contracts/topic_question.odcs.yaml`
- `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql`
- `dbt_project/models/marts/_schema_side_reasons.yml`
- `dbt_project/models/marts/_schema_topic_question.yml`
- `dbt_project/models/marts/topic_place_reason.sql`
- `dbt_project/models/marts/topic_place_reason_person.sql`
- `dbt_project/models/marts/topic_question.sql`
- `packages/llm/src/llm/claude/side_reasons.py`
- `packages/llm/src/llm/claude/tests/test_side_reasons.py`
- `pull_requests/pr-5969-review.md`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/SideReasons.tsx`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/components/home/sideReasons.test.tsx`
- `web_app/src/components/home/sideReasons.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/frame-analysis.md`
- `web_docs/docs/development/side-reasons.md`

## CI Status

See the PR checks on `93dea1be68b4`.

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
