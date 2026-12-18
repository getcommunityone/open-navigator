---
pr: 4595
branch: fix/4591-trusted-author-gate-runs
title: "fix(ci): the Trusted author check passes the owner's own pull requests (#4591)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: b5b9352c2bac1664c9a2046a7372a8e9ce496ee7
verdict: approve
---

# PR Review: fix(ci): the Trusted author check passes the owner's own pull requests (#4591)

## Summary

Automated review (#648) for PR #4595 on `fix/4591-trusted-author-gate-runs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.github/scripts/author_trust.py`
- `tests/test_author_trust_4510.py`
- `web_docs/docs/development/outside-contributions.md`

## CI Status

See the PR checks on `b5b9352c2bac`.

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
