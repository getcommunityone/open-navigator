---
pr: 3657
branch: perf/3551-push-cache-version
title: "perf(api): push cache version via POST /api/admin/cache-version after publish"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 167ae588f718ef524171c2a6467d1538afc34297
verdict: approve
---

# PR Review: perf(api): push cache version via POST /api/admin/cache-version after publish

## Summary

Automated review (#648) for PR #3657 on `perf/3551-push-cache-version`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/data_version.py`
- `api/main.py`
- `api/routes/cache_admin.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/warm_api.py`
- `pull_requests/pr-3657-review.md`
- `tests/test_cache_version_admin_3551.py`
- `web_docs/docs/development/api-warm-up.md`

## CI Status

See the PR checks on `167ae588f718`.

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
