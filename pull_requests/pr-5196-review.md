---
pr: 5196
branch: feat/5189-single-place-switcher-and-breadcrumbs
title: "feat(nav): make header the single place switcher, unify breadcrumbs, and wrap phone sub-tabs"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: a1bd77ce19486636ca8134c7cdb7694ddb09b7a1
verdict: approve
---

# PR Review: feat(nav): make header the single place switcher, unify breadcrumbs, and wrap phone sub-tabs

## Summary

Automated review (#648) for PR #5196 on `feat/5189-single-place-switcher-and-breadcrumbs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/phone-place-header.check.mjs`
- `web_app/src/components/HeaderPlaceScope.test.tsx`
- `web_app/src/components/LocationPickerDialog.test.tsx`
- `web_app/src/components/LocationPickerDialog.tsx`
- `web_app/src/components/PlaceScopeToggle.test.tsx`
- `web_app/src/components/PlaceScopeToggle.tsx`
- `web_app/src/components/home/HomeCandidateTopicCard.tsx`
- `web_app/src/components/home/HomeDataStories.test.tsx`
- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/components/search/SearchResultTabsMobile.test.tsx`
- `web_app/src/components/search/SearchResultTabsMobile.tsx`
- `web_app/src/pages/DataStories.test.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/UnifiedSearchStateFilter.test.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/development/your-town-pages.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `a1bd77ce1948`.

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
