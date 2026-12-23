---
pr: 5109
branch: fix/5106-dbt-no-usage-stats
title: "fix(hosting): dbt runs no longer send usage statistics, which hung them when the network froze"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: a1f1be7bdf6d1f6a5426f47e22a27cef47e5feb5
verdict: approve
---

# PR Review: fix(hosting): dbt runs no longer send usage statistics, which hung them when the network froze

## Summary

Automated review (#648) for PR #5109 on `fix/5106-dbt-no-usage-stats`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/hosting/src/hosting/dbt_guard.py`
- `packages/hosting/tests/test_dbt_guard_3751.py`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `a1f1be7bdf6d`.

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
