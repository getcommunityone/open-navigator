---
pr: 3535
branch: perf/3532-topic-cache-until-data-changes
title: "perf(api): keep cached topic answers until the served data changes, and warm every worker"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: be39a9c8074ccd0f2f225d2b0a6a6e537fa7ecc2
verdict: approve
---

# PR Review: perf(api): keep cached topic answers until the served data changes, and warm every worker

## Summary

Automated review (#648) for PR #3535 on `perf/3532-topic-cache-until-data-changes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/data_version.py`
- `api/main.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `packages/core-lib/tests/test_response_cache.py`
- `packages/hosting/src/hosting/warm_api.py`
- `packages/hosting/tests/test_warm_api_3527.py`
- `tests/test_data_version_3532.py`
- `web_docs/docs/development/api-warm-up.md`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `be39a9c8074c`.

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
