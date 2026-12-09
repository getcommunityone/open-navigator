---
pr: 2811
branch: feat/2563-street-drill-outlines
title: "feat(map): drill a state's data center sites to street level with names and building outlines"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 62da1300fbdd5350c57b2a5029e0246f3fbccecc
verdict: approve
---

# PR Review: feat(map): drill a state's data center sites to street level with names and building outlines

## Summary

Automated review (#648) for PR #2811 on `feat/2563-street-drill-outlines`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/locations-drill.check.mjs`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/SiteStreetMap.tsx`
- `web_app/src/components/stance/siteStreet.test.ts`
- `web_app/src/components/stance/siteStreet.ts`
- `web_app/src/index.css`
- `web_docs/docs/development/data-center-sites.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `62da1300fbdd`.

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
