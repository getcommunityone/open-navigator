---
pr: 3059
branch: ci/2640-pr-conventions-fork-checkout
title: "ci(pr-conventions): check out a fork PR's branch from the fork"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 18e052154ec259e19924969078703c84c0edbd5a
verdict: approve
---

# PR Review: ci(pr-conventions): check out a fork PR's branch from the fork

## Summary

Automated review (#648) for PR #3059 on `ci/2640-pr-conventions-fork-checkout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/workflows/pr-conventions.yml`
- `tests/test_pr_conventions.py`
- `web_docs/docs/development/dataops-walkthrough.md`

## CI Status

See the PR checks on `18e052154ec2`.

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
