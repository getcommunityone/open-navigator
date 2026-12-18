---
pr: 4520
branch: test/4518-money-test-stand-in
title: "test(api): use a stand-in name the secret scanner doesn't read as a key"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 66c38edced492585dbf77bd132d41bdc77389ed2
verdict: approve
---

# PR Review: test(api): use a stand-in name the secret scanner doesn't read as a key

## Summary

Automated review (#648) for PR #4520 on `test/4518-money-test-stand-in`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/test_api_money_flow_spending_4217.py`

## CI Status

See the PR checks on `66c38edced49`.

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
