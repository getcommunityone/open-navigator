---
pr: 4516
branch: fix/4484-verify-donation-webhooks
title: "fix(api): count a PayPal or Zeffy gift only when it is signed and completed (#4484)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: bd876a86c9c19815d0585400e734bb5d0f7d9c31
verdict: approve
---

# PR Review: fix(api): count a PayPal or Zeffy gift only when it is signed and completed (#4484)

## Summary

Automated review (#648) for PR #4516 on `fix/4484-verify-donation-webhooks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/donations.py`
- `tests/test_api_donations.py`
- `web_docs/docs/development/donations.md`

## CI Status

See the PR checks on `bd876a86c9c1`.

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
