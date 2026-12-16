---
pr: 3758
branch: ci/3756-cancel-outdated-checks
title: "ci: a new push to a PR cancels its older checks"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 2c8f4cb06d231842d8087b5ab51cc07bf864e9de
verdict: approve
---

# PR Review: ci: a new push to a PR cancels its older checks

## Summary

Automated review (#648) for PR #3758 on `ci/3756-cancel-outdated-checks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/ci-build-test.yml`
- `tests/test_ci_cancels_outdated_pr_runs_3756.py`
- `web_docs/docs/deployment/build-verification.md`

## CI Status

See the PR checks on `2c8f4cb06d23`.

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
