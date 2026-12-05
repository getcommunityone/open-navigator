---
pr: 1881
branch: fix/1403-durable-usage-log
title: "fix(usage): fsync usage rows per call and resolve worktree logs to main checkout"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 944d138ab574947077ede62bf00819c798e1ec88
verdict: approve
---

# PR Review: fix(usage): fsync usage rows per call and resolve worktree logs to main checkout

## Summary

Automated review (#648) for PR #1881 on `fix/1403-durable-usage-log`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/usage/__init__.py`
- `packages/llm/src/llm/usage/calls.py`
- `packages/llm/src/llm/usage/load_bronze.py`
- `packages/llm/src/llm/usage/report.py`
- `packages/llm/tests/test_usage.py`
- `web_docs/docs/development/llm-usage-tracking.md`

## CI Status

See the PR checks on `944d138ab574`.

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
