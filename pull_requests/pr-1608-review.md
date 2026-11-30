---
pr: 1608
branch: fix/1607-guard-test-pg-dsn
title: "fix(tests): failure-grid SQL tests run only against a database named *test"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 9b81e966dfa5bba299087184ee065c12ed42920e
verdict: request-changes
---

# PR Review: fix(tests): failure-grid SQL tests run only against a database named *test

## Summary

Automated review (#648) for PR #1608 on `fix/1607-guard-test-pg-dsn`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/test_failure_grid_800.py`
- `web_docs/docs/development/bronze-drop-incident-2026-11-30.md`

## CI Status

See the PR checks on `9b81e966dfa5`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: **findings**
- Fabricated data / personal / destructive: see findings

## Strengths

- (blocked on scan findings below)

## Findings

### 🔴 Blocking (Critical)

- Possible secret or credential pattern matched: `(?i)postgres(ql)?://[^:\s]+:[^@\s]+@…`

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**request-changes**
