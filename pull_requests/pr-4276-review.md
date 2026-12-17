---
pr: 4276
branch: fix/4183-cache-version-after-rebuild
title: "fix(api): move the data version locally when warm_api has no admin secret"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: ee53b6c763d322c8a8c7813cf64dddc66915a6f8
verdict: approve
---

# PR Review: fix(api): move the data version locally when warm_api has no admin secret

## Summary

Automated review (#648) for PR #4276 on `fix/4183-cache-version-after-rebuild`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/warm_api.py`
- `packages/hosting/tests/test_warm_api_3527.py`
- `tests/test_cache_version_admin_3551.py`
- `tests/test_warm_api_local_version_4183.py`
- `web_docs/docs/development/api-warm-up.md`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `ee53b6c763d3`.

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
