---
pr: 2147
branch: fix/2124-search-counts-timeout
title: "fix(search): run search and counts concurrently, log real errors, and show unavailable counts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 5b75e960d3ac4f767b69f7fc95c3d8c478c46ddc
verdict: approve
---

# PR Review: fix(search): run search and counts concurrently, log real errors, and show unavailable counts

## Summary

Automated review (#648) for PR #2147 on `fix/2124-search-counts-timeout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_search_counts_timeout.py`
- `web_app/src/lib/searchCategories.test.ts`
- `web_app/src/lib/searchCategories.ts`
- `web_app/src/pages/HomeV9.tsx`

## CI Status

See the PR checks on `5b75e960d3ac`.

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
