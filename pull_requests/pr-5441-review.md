---
pr: 5441
branch: feat/5440-search-box
title: "feat(web_app): header search box with recommended questions, matching icons and a brand kit"
author: jcbowyer
reviewed_at: 2026-12-27
reviewer: github-actions
head_sha: c9c6ee4675a66904a941ce88756f9d627014e1d1
verdict: approve
---

# PR Review: feat(web_app): header search box with recommended questions, matching icons and a brand kit

## Summary

Automated review (#648) for PR #5441 on `feat/5440-search-box`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-5441-review.md`
- `web_app/e2e/home-link.check.mjs`
- `web_app/public/communityone_icon_512.png`
- `web_app/public/communityone_logo.svg`
- `web_app/public/communityone_logo_192.png`
- `web_app/public/communityone_logo_64.png`
- `web_app/public/favicon.ico`
- `web_app/src/components/HeaderSearch.tsx`
- `web_app/src/components/SiteFooter.test.tsx`
- `web_app/src/components/SiteFooter.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/search/SearchBrowseStart.test.tsx`
- `web_app/src/components/search/SearchPanel.tsx`
- `web_app/src/components/search/SearchQuestions.tsx`
- `web_app/src/components/search/SearchStart.tsx`
- `web_app/src/hooks/useSearchSuggestions.ts`
- `web_app/src/pages/About.tsx`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/UnifiedSearchStateFilter.test.tsx`
- `web_app/src/utils/liveSearch.test.ts`
- `web_app/src/utils/liveSearch.ts`
- `web_app/src/utils/recentSearches.ts`
- `web_app/src/utils/searchPanel.test.ts`
- `web_app/src/utils/searchPanel.ts`
- `web_app/vite.config.ts`
- `web_docs/docs/development/brand-kit-images/example-events.png`
- `web_docs/docs/development/brand-kit-images/example-news-meeting.png`
- `web_docs/docs/development/brand-kit-images/logo.png`
- `web_docs/docs/development/brand-kit-images/topic-pictures.jpg`
- `web_docs/docs/development/brand-kit.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/unified-search.md`

## CI Status

See the PR checks on `c9c6ee4675a6`.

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
