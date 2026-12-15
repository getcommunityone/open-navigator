---
pr: 3746
branch: fix/3740-dockerignore-secrets
title: "fix(docker): keep nested env, state, key and cookie files out of the image"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: b50e99580dbb9288556483b8faa7dfa04db899cc
verdict: approve
---

# PR Review: fix(docker): keep nested env, state, key and cookie files out of the image

## Summary

Automated review (#648) for PR #3746 on `fix/3740-dockerignore-secrets`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.dockerignore`
- `tests/test_dockerignore_secrets_3740.py`

## CI Status

See the PR checks on `b50e99580dbb`.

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
