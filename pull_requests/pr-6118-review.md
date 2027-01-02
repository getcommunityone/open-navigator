---
pr: 6118
branch: perf/6116-fast-incremental-official-matcher
title: "perf(policy-questions): speed up local official-turn matcher and title-safe roster match"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: afb615e4fa77677fd3f6cdd65ee7190f4f232351
verdict: approve
---

# PR Review: perf(policy-questions): speed up local official-turn matcher and title-safe roster match

## Summary

Automated review (#648) for PR #6118 on `perf/6116-fast-incremental-official-matcher`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/leader_question_argument.sql`
- `packages/llm/src/llm/policy_questions/encoder.py`
- `packages/llm/src/llm/policy_questions/match_official_frames.py`
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py`

## CI Status

See the PR checks on `afb615e4fa77`.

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
