---
pr: 3809
branch: feat/2102-homelessness-p6-relocate-out
title: "feat(llm): add homelessness p6, programs that send people out of town"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 2f1f30d917d7b805f07ec32b50624624c1c05167
verdict: approve
---

# PR Review: feat(llm): add homelessness p6, programs that send people out of town

## Summary

Automated review (#648) for PR #3809 on `feat/2102-homelessness-p6-relocate-out`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/topic_readings.py`
- `packages/llm/src/llm/typesafe/propositions.py`
- `packages/llm/tests/fixtures/propositions/homelessness-and-shelters.yaml`
- `packages/llm/tests/test_propositions.py`
- `web_app/src/utils/propositionColor.ts`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `2f1f30d917d7`.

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
