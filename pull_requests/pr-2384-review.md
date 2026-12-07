---
pr: 2384
branch: perf/2383-api-response-cache
title: "perf(api): cache public API answers in memory so repeat visits don't re-read Neon"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: e620354e35519ce5ef1511250daaabe4ca8d4318
verdict: approve
---

# PR Review: perf(api): cache public API answers in memory so repeat visits don't re-read Neon

## Summary

Automated review (#648) for PR #2384 on `perf/2383-api-response-cache`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `packages/core-lib/tests/test_response_cache.py`
- `tests/test_api_response_cache_2383.py`
- `web_docs/docs/deployment/neon-deployment.md`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `e620354e3551`.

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
