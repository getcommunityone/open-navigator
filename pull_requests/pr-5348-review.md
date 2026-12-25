---
pr: 5348
branch: fix/5345-address-no-suffix
title: "fix(privacy): remove a speaker's address that has no street word"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 7165188cc30d9f3653cd80fd9b1d5d01bf5372ba
verdict: approve
---

# PR Review: fix(privacy): remove a speaker's address that has no street word

## Summary

Automated review (#648) for PR #5348 on `fix/5345-address-no-suffix`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`

## CI Status

See the PR checks on `7165188cc30d`.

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
