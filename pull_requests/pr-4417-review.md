---
pr: 4417
branch: test/4392-visitor-journeys
title: "test(web_app): the 16 visitor journeys in a real browser, with a conversion coverage page"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 22f38cac74ba643748d5fc62f664b3d362ffc010
verdict: approve
---

# PR Review: test(web_app): the 16 visitor journeys in a real browser, with a conversion coverage page

## Summary

Automated review (#648) for PR #4417 on `test/4392-visitor-journeys`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/home-link.check.mjs`
- `web_app/e2e/journeys.e2e.ts`
- `web_app/src/components/SiteHeader.test.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/components/home/TerritoryPills.test.tsx`
- `web_app/src/components/home/TerritoryPills.tsx`
- `web_app/src/lib/storyShareUrl.test.ts`
- `web_app/src/lib/storyShareUrl.ts`
- `web_app/src/pages/town/TownLayout.tsx`
- `web_docs/docs/development/accessibility.md`
- `web_docs/docs/development/conversion-coverage.md`

## CI Status

See the PR checks on `22f38cac74ba`.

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
