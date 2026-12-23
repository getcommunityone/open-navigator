---
pr: 5181
branch: feat/5177-unify-inner-nav
title: "feat(nav): unify inner-page breadcrumbs and simplify mobile sub-navigation"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 786310c622a161816fcfa805ff27b9322130d1a0
verdict: approve
---

# PR Review: feat(nav): unify inner-page breadcrumbs and simplify mobile sub-navigation

## Summary

Automated review (#648) for PR #5181 on `feat/5177-unify-inner-nav`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/PageBreadcrumb.test.tsx`
- `web_app/src/components/PageBreadcrumb.tsx`
- `web_app/src/components/search/SearchResultTabsMobile.test.tsx`
- `web_app/src/components/search/SearchResultTabsMobile.tsx`
- `web_app/src/data/seo/routes.json`
- `web_app/src/pages/DataStories.test.tsx`
- `web_app/src/pages/DataStories.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/UnifiedSearchStateFilter.test.tsx`
- `web_app/src/pages/howitworks/HowItWorks.test.tsx`
- `web_app/src/pages/howitworks/HowItWorks.tsx`
- `web_app/src/pages/howitworks/HowItWorksGuide.tsx`
- `web_app/src/pages/howitworks/guides.tsx`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_docs/docs/development/site-look-and-navigation.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/development/your-town-pages.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `786310c622a1`.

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
