---
pr: 5886
branch: feat/5884-search-type-counts
title: "feat(search): show live counts on the \"Search by type\" chips (#5884)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 3ccca581a9b3289cad697688cb50e8969f47cced
verdict: approve
---

# PR Review: feat(search): show live counts on the "Search by type" chips (#5884)

## Summary

Automated review (#648) for PR #5886 on `feat/5884-search-type-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_counts_only_1225.py`
- `web_app/src/components/HeaderSearch.test.tsx`
- `web_app/src/components/HeaderSearch.tsx`
- `web_app/src/hooks/useHeaderSearchCounts.test.ts`
- `web_app/src/hooks/useHeaderSearchCounts.ts`
- `web_docs/docs/development/brand-kit.md`

## CI Status

See the PR checks on `3ccca581a9b3`.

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
