---
pr: 4274
branch: fix/4162-search-tab-timed-out-count
title: "fix(search): keep a result tab whose count timed out"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: fa06699db45d4b8051d7759496ab5e5aac18eb37
verdict: approve
---

# PR Review: fix(search): keep a result tab whose count timed out

## Summary

Automated review (#648) for PR #4274 on `fix/4162-search-tab-timed-out-count`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_timed_out_types_4162.py`
- `web_app/src/lib/searchTabCounts.ts`
- `web_app/src/lib/searchTabState.test.ts`
- `web_app/src/lib/searchTabState.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/development/search-cache-and-query-budget.md`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `fa06699db45d`.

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
