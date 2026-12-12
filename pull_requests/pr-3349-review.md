---
pr: 3349
branch: fix/3346-divisive-questions
title: "fix(questions): ask what people split on and name both sides, for all 7 topics (#3346)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: df9410a48a6c5f254f5851a396e6393bba951c80
verdict: approve
---

# PR Review: fix(questions): ask what people split on and name both sides, for all 7 topics (#3346)

## Summary

Automated review (#648) for PR #3349 on `fix/3346-divisive-questions`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/topic_question.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_question.yml`
- `dbt_project/models/marts/topic_question.sql`
- `dbt_project/seeds/_schema_pass2_question.yml`
- `dbt_project/seeds/pass2_question.csv`
- `packages/llm/src/llm/claude/meeting_pass2.py`
- `packages/llm/src/llm/claude/question_seed.py`
- `packages/llm/src/llm/claude/tests/test_meeting_pass2_sides.py`
- `packages/llm/src/llm/gemini/audio_extract.py`
- `packages/llm/tests/test_question_seed.py`
- `web_docs/docs/development/meeting-reading-tables.md`
- `web_docs/docs/development/topic-questions-rule.md`

## CI Status

See the PR checks on `df9410a48a6c`.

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
