---
pr: 2287
branch: fix/2286-rewrite-batch-split
title: "fix(openpublica): rewrite submit splits into batches under the size limit and never resends a pending meeting"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 859a76780560f951141a6bfd173a2b56426291b0
verdict: approve
---

# PR Review: fix(openpublica): rewrite submit splits into batches under the size limit and never resends a pending meeting

## Summary

Automated review (#648) for PR #2287 on `fix/2286-rewrite-batch-split`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/openpublica/rewrite.py`
- `packages/llm/tests/test_openpublica_rewrite.py`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `859a76780560`.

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
