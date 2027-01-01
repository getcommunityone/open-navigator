---
pr: 6030
branch: feat/5940-official-frame-matcher
title: "feat(llm): zero-cost local-embedding matcher for official turns (#5940)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 97c2a742d1d61904fa280f28fd003a0540101dc0
verdict: approve
---

# PR Review: feat(llm): zero-cost local-embedding matcher for official turns (#5940)

## Summary

Automated review (#648) for PR #6030 on `feat/5940-official-frame-matcher`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/policy_questions.py`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_leader_question_argument.yml`
- `dbt_project/models/marts/leader_question_argument.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/policy_questions/_staging_policy_questions.yml`
- `dbt_project/models/staging/policy_questions/stg_official_turn_reason_match.sql`
- `packages/llm/src/llm/policy_questions/match_official_frames.py`
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py`
- `tests/test_api_leader_frame_analysis_5938.py`
- `web_docs/docs/development/leader-frame-analysis-design.md`

## CI Status

See the PR checks on `97c2a742d1d6`.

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
