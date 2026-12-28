---
pr: 5485
branch: feat/5484-home-top-headline-search-weekly
title: "feat(home): open Home with the headline, one search box and the weekly email button (#5484)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: a9647755e811510b958a95b1ba29148666afada5
verdict: approve
---

# PR Review: feat(home): open Home with the headline, one search box and the weekly email button (#5484)

## Summary

Automated review (#648) for PR #5485 on `feat/5484-home-top-headline-search-weekly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/journeys.e2e.ts`
- `web_app/src/components/HeaderSearch.test.tsx`
- `web_app/src/components/HeaderSearch.tsx`
- `web_app/src/components/NewsletterSignup.test.tsx`
- `web_app/src/components/NewsletterSignup.tsx`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/feed/FeedRails.test.tsx`
- `web_app/src/components/feed/FeedRails.tsx`
- `web_app/src/components/home/FindMyTown.test.tsx`
- `web_app/src/components/home/FindMyTown.tsx`
- `web_app/src/components/home/HomeHero.oneSearchBox.test.ts`
- `web_app/src/components/home/HomeHero.repeatSearch.test.ts`
- `web_app/src/components/home/HomeHero.test.tsx`
- `web_app/src/components/home/HomeHero.tsx`
- `web_app/src/components/home/firstScreenFollow.test.tsx`
- `web_app/src/pages/HomeV9.sectionOrder.test.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/development/new-layout-plan.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`

## CI Status

See the PR checks on `a9647755e811`.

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
