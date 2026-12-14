---
pr: 3548
branch: perf/3540-cache-allowlist
title: "perf(api): cache every public route that is safe until the next publish"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: df908bc448ed4f16c839ca5c1ee1046ad227e8c7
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
- `tests/test_response_cache_allowlist_3540.py`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `df908bc448ed`.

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
