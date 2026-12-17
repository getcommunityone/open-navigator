---
pr: 4227
branch: chore/4211-old-page-redirects
title: "chore(web_app): redirect or retire the old pages on the site map"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 336ce0c57ee54a413d10a78efdb05980dc7e8c2a
verdict: approve-with-nits
---

# PR Review: chore(web_app): redirect or retire the old pages on the site map

## Summary

Automated review (#648) for PR #4227 on `chore/4211-old-page-redirects`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `web_app/src/App.tsx`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/components/GetInvolved.test.tsx`
- `web_app/src/components/GetInvolved.tsx`
- `web_app/src/components/KeepQueryRedirect.tsx`
- `web_app/src/components/loading/loadingKit.guard.test.ts`
- `web_app/src/data/causes.ts`
- `web_app/src/data/exploreActionPhases.ts`
- `web_app/src/data/homeQuickNavFlyouts.tsx`
- `web_app/src/data/oldPageRedirects.test.tsx`
- `web_app/src/data/oldPageRedirects.ts`
- `web_app/src/data/seo/routes.json`
- `web_app/src/pages/About.tsx`
- `web_app/src/pages/AdvocacyTopics.tsx`
- `web_app/src/pages/Analytics.tsx`
- `web_app/src/pages/Dashboard.tsx`
- `web_app/src/pages/DebateGrader.tsx`
- `web_app/src/pages/DecisionDetail.tsx`
- `web_app/src/pages/Documents.tsx`
- `web_app/src/pages/FactChecking.tsx`
- `web_app/src/pages/Heatmap.tsx`
- `web_app/src/pages/Home.tsx`
- `web_app/src/pages/NonprofitsHF.tsx`
- `web_app/src/pages/NotFound.tsx`
- `web_app/src/pages/Opportunities.tsx`
- `web_app/src/pages/Services.tsx`
- `web_app/src/pages/Support.tsx`
- `web_app/src/pages/design-lab/DesignLabCompare.tsx`
- `web_app/src/pages/design-lab/DesignLabRoute.tsx`
- `web_app/src/pages/design-lab/muse-wonder/data.ts`
- `web_app/src/pages/design-lab/muse-wonder/explorer.tsx`
- `web_app/src/pages/design-lab/muse-wonder/lab.css`
- `web_app/src/pages/design-lab/muse-wonder/map.tsx`
- `web_app/src/pages/design-lab/muse-wonder/search.tsx`
- `web_app/src/pages/design-lab/muse-wonder/shared.tsx`
- `web_app/src/pages/design-lab/muse-wonder/stance.tsx`
- `web_app/src/pages/design-lab/muse-wonder/stories.tsx`
- `web_app/src/pages/design-lab/registry.ts`
- `web_app/src/styles/noAllCaps.test.ts`
- …and 11 more

## CI Status

See the PR checks on `336ce0c57ee5`.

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

**approve-with-nits**
