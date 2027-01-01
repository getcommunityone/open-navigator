---
pr: 6002
branch: fix/6001-saved-answers-code-version
title: "fix(api): answers saved by the old code are not served after an update (#6001)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 9151b676c8a659175d5d2faa9db17a894262de7b
verdict: approve
---

# PR Review: fix(api): answers saved by the old code are not served after an update (#6001)

## Summary

Automated review (#648) for PR #6002 on `fix/6001-saved-answers-code-version`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/version.py`
- `packages/core-lib/src/core_lib/http/response_cache.py`
- `tests/test_response_cache_code_version_6001.py`
- `web_docs/docs/development/api-warm-up.md`

## CI Status

See the PR checks on `9151b676c8a6`.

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
