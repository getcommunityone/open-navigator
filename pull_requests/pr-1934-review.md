---
pr: 1934
branch: fix/1933-money-flow-grants-index
title: "fix(api): money-flow grants query uses the amount index (NULLS LAST)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: b106eb93e66481d661ab5d38a8b8c124b938901d
verdict: approve
---

# PR Review: fix(api): money-flow grants query uses the amount index (NULLS LAST)

## Summary

Automated review (#648) for PR #1934 on `fix/1933-money-flow-grants-index`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/money_flow.py`

## CI Status

See the PR checks on `b106eb93e664`.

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
