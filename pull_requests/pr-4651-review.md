---
pr: 4651
branch: feat/4330-unserved-search-notice
title: "feat(search): report unserved search types instead of showing 0 (#4330)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: c58be7bcde52a76c83b5e3959703ea4b718077ba
verdict: approve
---

# PR Review: feat(search): report unserved search types instead of showing 0 (#4330)

## Summary

Automated review (#648) for PR #4651 on `feat/4330-unserved-search-notice`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `tests/test_api_search_unserved_types_4330.py`
- `web_app/src/lib/searchTabCounts.test.ts`
- `web_app/src/lib/searchTabCounts.ts`
- `web_app/src/lib/searchTabState.test.ts`
- `web_app/src/lib/searchTabState.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `c58be7bcde52`.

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
