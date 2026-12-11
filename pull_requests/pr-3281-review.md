---
pr: 3281
branch: fix/2792-locations-layer
title: "fix(home): locations layer shows plain counties, keys the group circle, counts sites not shown (#2792)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 804ed6a34c0b66a09c5ed1f30ed01fcbf2dab6de
verdict: approve
---

# PR Review: fix(home): locations layer shows plain counties, keys the group circle, counts sites not shown (#2792)

## Summary

Automated review (#648) for PR #3281 on `fix/2792-locations-layer`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/home/locationsLayer.ts`
- `web_app/src/components/stance/siteLayer2792.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_docs/docs/development/map-colour-rule.md`

## CI Status

See the PR checks on `804ed6a34c0b`.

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
