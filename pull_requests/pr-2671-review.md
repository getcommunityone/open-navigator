---
pr: 2671
branch: feat/2665-drilled-map-two-kpis
title: "feat(home): drilled map title shows two KPIs, the state's meetings and the hovered county's"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 3e8687a6737605e6e7feb06f3b464fa951822397
verdict: approve
---

# PR Review: feat(home): drilled map title shows two KPIs, the state's meetings and the hovered county's

## Summary

Automated review (#648) for PR #2671 on `feat/2665-drilled-map-two-kpis`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2665/after-county-hover.png`
- `pull_requests/assets/2665/after-no-hover.png`
- `pull_requests/assets/2665/before-county-hover.png`
- `pull_requests/assets/2665/before-no-hover.png`
- `web_app/src/components/home/DrilledMeetingKpis.test.tsx`
- `web_app/src/components/home/DrilledMeetingKpis.tsx`
- `web_app/src/components/home/HomeOutcomesScroller.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/calloutPlacement.test.tsx`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2631-numbers-card-always-in-column.md`
- `web_docs/docs/guides/data-stories-changes/2026-12-08-2665-two-meeting-kpis.md`

## CI Status

See the PR checks on `3e8687a67376`.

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
