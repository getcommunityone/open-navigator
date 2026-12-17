---
pr: 4272
branch: feat/4267-search-filters-kept
title: "feat(search): keep every filter, offer a way on when nothing is found, and group result types"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: ed0db2e84aa4e1b44189597052ac90015cbd493c
verdict: approve
---

# PR Review: feat(search): keep every filter, offer a way on when nothing is found, and group result types

## Summary

Automated review (#648) for PR #4272 on `feat/4267-search-filters-kept`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/home-link.check.mjs`
- `web_app/src/components/PhoneNav.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/search/FilterChips.tsx`
- `web_app/src/components/search/NothingFound.test.tsx`
- `web_app/src/components/search/NothingFound.tsx`
- `web_app/src/components/search/SearchStart.tsx`
- `web_app/src/components/search/TickBox.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/UnifiedSearchStateFilter.test.tsx`
- `web_app/src/utils/headerPlace.test.ts`
- `web_app/src/utils/headerPlace.ts`
- `web_app/src/utils/resultGroups.test.ts`
- `web_app/src/utils/resultGroups.ts`
- `web_app/src/utils/searchUrl.test.ts`
- `web_app/src/utils/searchUrl.ts`
- `web_docs/docs/development/meeting-body-filter.md`
- `web_docs/docs/guides/site-navigation.md`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `ed0db2e84aa4`.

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
