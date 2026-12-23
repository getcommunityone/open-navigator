---
pr: 5167
branch: perf/2345-lock-safe-loaders-2
title: "perf(db): move the LLM usage loader onto lock-safe ensure_columns (#2345)"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: fd806c7e3368178acb32bd3e0f09dd67f9124257
verdict: approve
---

# PR Review: perf(db): move the LLM usage loader onto lock-safe ensure_columns (#2345)

## Summary

Automated review (#648) for PR #5167 on `perf/2345-lock-safe-loaders-2`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/llm/src/llm/usage/load_bronze.py`
- `packages/llm/tests/test_usage_step_label_3031.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `fd806c7e3368`.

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
