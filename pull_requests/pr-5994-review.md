---
pr: 5994
branch: fix/5887-leaders-count-on-db-error
title: "fix(search): a database error leaves the officials count out instead of showing 0"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 4c0da030858fa6319811f0107ceb4c4bbf7c4b90
verdict: approve
---

# PR Review: fix(search): a database error leaves the officials count out instead of showing 0

## Summary

Automated review (#648) for PR #5994 on `fix/5887-leaders-count-on-db-error`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_counts_only_1225.py`

## CI Status

See the PR checks on `4c0da030858f`.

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
