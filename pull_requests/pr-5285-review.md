---
pr: 5285
branch: fix/5284-census-map-one-scrollbar
title: "fix(web_app): one scrollbar on the map page, and Analysis only in the admin menu"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: b76456e2eb180e29cfd25531e8f083ae91cd140d
verdict: approve
---

# PR Review: fix(web_app): one scrollbar on the map page, and Analysis only in the admin menu

## Summary

Automated review (#648) for PR #5285 on `fix/5284-census-map-one-scrollbar`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/CensusMetricBrowserPanel.tsx`
- `web_app/src/components/DataExplorerLayout.tsx`
- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`
- `web_docs/docs/guides/data-explorer-matrix-map.md`

## CI Status

See the PR checks on `b76456e2eb18`.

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
