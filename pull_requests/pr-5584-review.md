---
pr: 5584
branch: feat/5568-search-towns-and-all
title: "feat(search): towns come up as you type, and results open on All"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 71ae52ca9040ae575703b7b2c9a47ad85cbfeabd
verdict: approve
---

# PR Review: feat(search): towns come up as you type, and results open on All

## Summary

Automated review (#648) for PR #5584 on `feat/5568-search-towns-and-all`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `api/routes/zip_lookup.py`
- `api/search_topics.py`
- `tests/test_api_search_counts_only_1225.py`
- `tests/test_api_search_place_nicknames_4425.py`
- `tests/test_api_search_towns_topics_5568.py`
- `web_app/src/components/HeaderSearch.tsx`
- `web_app/src/components/search/AllResults.test.tsx`
- `web_app/src/components/search/AllResults.tsx`
- `web_app/src/components/search/NothingFound.test.tsx`
- `web_app/src/components/search/NothingFound.tsx`
- `web_app/src/components/search/ResultRows.test.tsx`
- `web_app/src/components/search/ResultRows.tsx`
- `web_app/src/components/search/SearchKindTabs.test.tsx`
- `web_app/src/components/search/SearchKindTabs.tsx`
- `web_app/src/components/search/SearchPanel.tsx`
- `web_app/src/hooks/useSearchSuggestions.ts`
- `web_app/src/lib/api.types.ts`
- `web_app/src/lib/markWords.tsx`
- `web_app/src/lib/searchTabCounts.test.ts`
- `web_app/src/lib/searchTabCounts.ts`
- `web_app/src/lib/searchTabState.test.ts`
- `web_app/src/lib/searchTabState.ts`
- `web_app/src/pages/UnifiedSearch.picked.test.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/utils/resultGroups.test.ts`
- `web_app/src/utils/resultGroups.ts`
- `web_app/src/utils/searchPanel.test.ts`
- `web_app/src/utils/searchPanel.ts`
- `web_app/src/utils/searchUrl.test.ts`
- `web_app/src/utils/searchUrl.ts`
- `web_app/src/utils/townSuggestions.test.ts`
- `web_app/src/utils/townSuggestions.ts`
- `web_docs/docs/development/brand-kit.md`
- `web_docs/docs/development/search-cache-and-query-budget.md`
- `web_docs/docs/development/search-towns-and-all-results.md`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/guides/site-navigation.md`
- `web_docs/sidebars.ts`

## CI Status

See the PR checks on `71ae52ca9040`.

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
