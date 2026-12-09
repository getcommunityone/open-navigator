---
pr: 2818
branch: feat/2815-site-building-popup
title: "feat(map): show a data center's building in a large popup with satellite and street views"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: ed35fec4b7e4e0a704d3f93817569db37f2dd8e8
verdict: approve
---

# PR Review: feat(map): show a data center's building in a large popup with satellite and street views

## Summary

Automated review (#648) for PR #2818 on `feat/2815-site-building-popup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/stance/SiteBuildingDialog.tsx`
- `web_app/src/components/stance/SiteCard.aboveOpen.test.tsx`
- `web_app/src/components/stance/SiteCard.tsx`
- `web_app/src/components/stance/SiteSatellite.tsx`
- `web_app/src/components/stance/buildingFactLines.test.ts`
- `web_app/src/components/stance/siteDetails.ts`
- `web_app/src/index.css`
- `web_docs/docs/development/data-center-sites.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `ed35fec4b7e4`.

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
