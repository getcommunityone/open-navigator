---
pr: 5511
branch: fix/5510-maps-section-one-name
title: "fix(web_app): the page the Maps tab opens is named Maps, and the cards page gets its own name (#5510)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: e978d6b98c0a7a2c02e99935d3505654e0a6be35
verdict: approve
---

# PR Review: fix(web_app): the page the Maps tab opens is named Maps, and the cards page gets its own name (#5510)

## Summary

Automated review (#648) for PR #5511 on `fix/5510-maps-section-one-name`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/index.html`
- `web_app/src/data/seo/routes.json`
- `web_app/src/pages/MapsPage.test.tsx`
- `web_app/src/pages/MapsPage.tsx`
- `web_app/src/utils/plainNames.test.ts`
- `web_app/src/utils/plainNames.ts`
- `web_app/src/utils/routeMeta.test.ts`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/top-navigation-decision.md`
- `web_docs/docs/guides/site-navigation.md`
- `web_docs/docs/operations/seo-sitelinks.md`

## CI Status

See the PR checks on `e978d6b98c0a`.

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
