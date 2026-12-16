---
pr: 4166
branch: test/244-live-city-limits-check
title: "test(core): check who governs eight addresses near city limits against the live Census Geocoder"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: d2a0f2bbf3a1fd05548e275e474c164c2c407d7a
verdict: approve
---

# PR Review: test(core): check who governs eight addresses near city limits against the live Census Geocoder

## Summary

Automated review (#648) for PR #4166 on `test/244-live-city-limits-check`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/test_governing_body_live_244.py`
- `web_docs/docs/development/governing-bodies.md`

## CI Status

See the PR checks on `d2a0f2bbf3a1`.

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
