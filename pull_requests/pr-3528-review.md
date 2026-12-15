---
pr: 3528
branch: feat/3527-warm-api
title: "feat(hosting): warm the API after a rebuild, so the first home page load is fast"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 8be6e4ca5dd7a4da7552b83e01fc4082fe1f7b9d
verdict: approve
---

# PR Review: feat(hosting): warm the API after a rebuild, so the first home page load is fast

## Summary

Automated review (#648) for PR #3528 on `feat/3527-warm-api`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `packages/hosting/src/hosting/warm_api.py`
- `packages/hosting/tests/test_warm_api_3527.py`
- `web_docs/docs/development/api-warm-up.md`

## CI Status

See the PR checks on `8be6e4ca5dd7`.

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
