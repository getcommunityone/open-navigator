---
pr: 2033
branch: fix/2007-curated-question-centroids
title: "fix(policy-questions): seed centroids for curated featured questions and deduplicate stg_question_instance"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 4af4458f045b0e34e88baf1eaa56fc643ca0b3b9
verdict: approve
---

# PR Review: fix(policy-questions): seed centroids for curated featured questions and deduplicate stg_question_instance

## Summary

Automated review (#648) for PR #2033 on `fix/2007-curated-question-centroids`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/policy_questions/stg_question_instance.sql`
- `packages/llm/src/llm/policy_questions/assign_instances.py`
- `packages/llm/src/llm/policy_questions/cluster_questions.py`
- `packages/llm/src/llm/policy_questions/curated.py`
- `tests/db/test_stg_question_instance_dedupe_2007.py`
- `tests/test_policy_questions_curated_2007.py`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `4af4458f045b`.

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
