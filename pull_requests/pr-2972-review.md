---
pr: 2972
branch: chore/2971-nightly-serving-build
title: "chore(nightly): rebuild every served model after the load, and report any that didn't build"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: a62909640829988d7ef1feb5fe3eedf769c6d5b0
verdict: approve
---

# PR Review: chore(nightly): rebuild every served model after the load, and report any that didn't build

## Summary

Automated review (#648) for PR #2972 on `chore/2971-nightly-serving-build`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `packages/hosting/src/hosting/serving_build_check.py`
- `packages/hosting/tests/test_serving_build_check_2971.py`
- `web_docs/docs/development/nightly-crawl.md`

## CI Status

See the PR checks on `a62909640829`.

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
