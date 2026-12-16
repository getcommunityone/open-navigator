---
pr: 4158
branch: perf/4139-search-query-budget
title: "perf(search): count-only tab counts, a four-type preview and a bounded search cache"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 5654c8ce794e30068d23d5f05d81a041c2530273
verdict: approve
---

# PR Review: perf(search): count-only tab counts, a four-type preview and a bounded search cache

## Summary

Automated review (#648) for PR #4158 on `perf/4139-search-query-budget`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/cache_admin.py`
- `api/routes/search.py`
- `api/search_cache.py`
- `conftest.py`
- `tests/test_api_search_cache_4139.py`
- `web_app/src/lib/searchTabCounts.test.ts`
- `web_app/src/lib/searchTabCounts.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/development/api-warm-up.md`
- `web_docs/docs/development/search-cache-and-query-budget.md`

## CI Status

See the PR checks on `5654c8ce794e`.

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
