---
pr: 4939
branch: fix/4938-analysis-id-guard-percent
title: "fix(llm): escape percent signs in the analysis id guard query"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: a5184c45d083ba4806c2e109cfec5d4728f28b0d
verdict: approve
---

# PR Review: fix(llm): escape percent signs in the analysis id guard query

## Summary

Automated review (#648) for PR #4939 on `fix/4938-analysis-id-guard-percent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/enrichment/analysis_id_guard.py`
- `packages/llm/tests/test_analysis_id_guard_4841.py`

## CI Status

See the PR checks on `a5184c45d083`.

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
