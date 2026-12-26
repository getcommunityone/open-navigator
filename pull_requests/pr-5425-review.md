---
pr: 5425
branch: feat/4321-meeting-references-rescue
title: "feat(llm): identify organizations and leaders mentioned in meetings (code, model, tests)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 2d1637895660b1fbf062f3667e7faa2f73342e9f
verdict: approve
---

# PR Review: feat(llm): identify organizations and leaders mentioned in meetings (code, model, tests)

## Summary

Automated review (#648) for PR #5425 on `feat/4321-meeting-references-rescue`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_meeting_reference.yml`
- `dbt_project/models/intermediate/int_meeting_reference__organization.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/llm/src/llm/mentions/referenced/__init__.py`
- `packages/llm/src/llm/mentions/referenced/check.py`
- `packages/llm/src/llm/mentions/referenced/lines.py`
- `packages/llm/src/llm/mentions/referenced/officials.py`
- `packages/llm/src/llm/mentions/referenced/prompt.py`
- `packages/llm/src/llm/mentions/referenced/run.py`
- `packages/llm/src/llm/mentions/referenced/sweep.py`
- `packages/llm/tests/test_meeting_references_4321.py`

## CI Status

See the PR checks on `2d1637895660`.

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
