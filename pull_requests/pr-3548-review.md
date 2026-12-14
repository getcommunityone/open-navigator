---
pr: 3548
branch: perf/3540-cache-allowlist
title: "perf(api): cache every public route that is safe until the next publish"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 4184ce5fbf9e8d36bff66f07abf476e59efdf8ed
verdict: approve
---

# PR Review: perf(api): cache every public route that is safe until the next publish

## Summary

Automated review (#648) for PR #3548 on `perf/3540-cache-allowlist`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `packages/core-lib/tests/test_response_cache.py`
- `pull_requests/pr-3548-review.md`
- `tests/test_api_editions.py`
- `tests/test_response_cache_allowlist_3540.py`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `4184ce5fbf9e`.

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
