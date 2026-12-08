---
pr: 2648
branch: feat/2641-site-cluster-drilldown
title: "feat(stories): drill into data center clusters down to each site, with a satellite view"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 52345e8340b13b8c2d6722e828860b8b5b6975df
verdict: approve
---

# PR Review: feat(stories): drill into data center clusters down to each site, with a satellite view

## Summary

Automated review (#648) for PR #2648 on `feat/2641-site-cluster-drilldown`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/SiteSatellite.tsx`
- `web_app/src/components/stance/StoryCountyMap.tsx`
- `web_app/src/components/stance/siteLinks.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_app/src/components/stance/siteZoom.test.ts`
- `web_app/src/styles/stance.css`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `52345e8340b1`.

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
