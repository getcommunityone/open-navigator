---
pr: 6110
branch: fix/5992-search-counts-on-db-error
title: "fix(search): a database error no longer shows 0 for 13 kinds of result"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 1e72dc2dbe2046b87cb170a195f9e0c58edf615f
verdict: approve
---

# PR Review: fix(search): a database error no longer shows 0 for 13 kinds of result

## Summary

Automated review (#648) for PR #6110 on `fix/5992-search-counts-on-db-error`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_count_errors_5992.py`
- `web_docs/docs/development/search-cache-and-query-budget.md`

## CI Status

See the PR checks on `1e72dc2dbe20`.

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
