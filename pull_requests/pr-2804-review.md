---
pr: 2804
branch: fix/2801-state-bubbles-cluster-style
title: "fix(map): national location circles match the drilled map's slate circles, not teal"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 042fed28fa12976b22b29aec11f91a11d9d6d5a4
verdict: approve
---

# PR Review: fix(map): national location circles match the drilled map's slate circles, not teal

## Summary

Automated review (#648) for PR #2804 on `fix/2801-state-bubbles-cluster-style`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/assets/2801/after-drill-texas.png`
- `pull_requests/assets/2801/after-national-phone.png`
- `pull_requests/assets/2801/after-national.png`
- `pull_requests/assets/2801/before-national.png`
- `web_app/src/components/stance/SiteMarks.stateBubbles.test.tsx`
- `web_app/src/components/stance/SiteMarks.tsx`
- `web_app/src/components/stance/siteMarkers.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_docs/docs/development/map-colour-rule.md`
- `web_docs/docs/guides/data-stories-changes/2026-12-09-2801-state-circles-slate.md`

## CI Status

See the PR checks on `042fed28fa12`.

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
