---
pr: 3019
branch: fix/2883-response-cache-test-404
title: "fix(api): keep the response cache probe ahead of the SPA catch-all"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 60d06a62624cbbf1203f23492740df727a1295fb
verdict: approve
---

# PR Review: fix(api): keep the response cache probe ahead of the SPA catch-all

## Summary

Automated review (#648) for PR #3019 on `fix/2883-response-cache-test-404`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/test_api_response_cache_2383.py`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `60d06a62624c`.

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
