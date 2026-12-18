---
pr: 4645
branch: fix/4616-surname-place-address-privacy
title: "fix(privacy): mask addresses for speakers with place-word surnames (#4616)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: b001a0e0415a334c96946809eafcd6a13f97356d
verdict: approve
---

# PR Review: fix(privacy): mask addresses for speakers with place-word surnames (#4616)

## Summary

Automated review (#648) for PR #4645 on `fix/4616-surname-place-address-privacy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `b001a0e0415a`.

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
