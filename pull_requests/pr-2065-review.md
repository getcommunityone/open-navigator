---
pr: 2065
branch: chore/1942-retire-census-map-legacy
title: "chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: ef2113be998deef163b1682fbb4e8e9c8255b2fe
verdict: approve
---

# PR Review: chore(web): retire legacy /data-explorer/map-legacy routes and CensusMapPage

## Summary

Automated review (#648) for PR #2065 on `chore/1942-retire-census-map-legacy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/App.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_app/src/pages/CensusMapPage.tsx`
- `web_app/src/utils/dataExplorerPaths.test.ts`
- `web_app/src/utils/dataExplorerPaths.ts`

## CI Status

See the PR checks on `ef2113be998d`.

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
