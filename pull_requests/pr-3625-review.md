---
pr: 3625
branch: perf/3537-shared-response-cache
title: "perf(api): add shared on-disk second-level response cache across API workers"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: ae04e0261838606d9c16f2e510d96bb5a8d1eef5
verdict: approve
---

# PR Review: perf(api): add shared on-disk second-level response cache across API workers

## Summary

Automated review (#648) for PR #3625 on `perf/3537-shared-response-cache`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/http/response_cache.py`
- `packages/core-lib/tests/test_response_cache.py`
- `packages/hosting/src/hosting/warm_api.py`
- `pull_requests/pr-3625-review.md`
- `tests/test_api_response_cache_2383.py`
- `tests/test_data_version_3538.py`
- `web_docs/docs/development/api-warm-up.md`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `ae04e0261838`.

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
