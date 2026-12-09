---
pr: 2842
branch: fix/2831-street-pins-bigger
title: "fix(map): bigger street-drill pins; a pin click zooms in and opens the building popup for every site"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 439a4d6d1521407c7d613c79fe1d843cc8d349bd
verdict: approve
---

# PR Review: fix(map): bigger street-drill pins; a pin click zooms in and opens the building popup for every site

## Summary

Automated review (#648) for PR #2842 on `fix/2831-street-pins-bigger`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/SiteBuildingDialog.tsx`
- `web_app/src/components/stance/SiteCard.aboveOpen.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/clusterMap.tsx`
- `web_app/src/components/stance/siteStreet.test.ts`
- `web_app/src/components/stance/siteStreet.ts`
- `web_app/src/index.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `439a4d6d1521`.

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
