---
pr: 2608
branch: fix/2607-mask-house-addresses
title: "fix(privacy): mask house addresses in served passages with no cue or a caption-split number"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 9831c1ebf36ae8198080bf94241ec9382872ea18
verdict: approve
---

# PR Review: fix(privacy): mask house addresses in served passages with no cue or a caption-split number

## Summary

Automated review (#648) for PR #2608 on `fix/2607-mask-house-addresses`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`

## CI Status

See the PR checks on `9831c1ebf36a`.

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
