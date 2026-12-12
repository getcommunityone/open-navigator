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

## Coordinator review

Checked by hand:
- The unmapped-sites line is built only from two real counts: the card's `/api/data-centers/sites` and the map's `/site-points`. With either count missing, or nothing missing, it says nothing. No number is made up (CLAUDE.md, "No Fabricated Data").
- The wording is "aren't shown on the map". The card count includes unpublished sites, so "have no map location" would be false for some of them.
- Only one layer shows: counties are plain while locations are on (AGENTS.md "One thing at a time"). The key names every mark drawn, and the group-circle row appears only when a group circle is drawn (chart-title-and-legend rule).
- Screenshots of Alabama and the national map look right. The Northeast circles are still close but no longer overlap (noted in the PR body).
- vitest home + stance 827/827; tsc clean. The doc is updated in the same PR.

Verdict: **approve**. No blocking findings.
