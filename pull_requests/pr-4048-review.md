---
pr: 4048
branch: fix/4044-location-cluster-key
title: "fix(map): job center and shelter map keys stop naming data center sites"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 7a9244a8508a4315955a3aab54cf7cfc03a49268
verdict: approve
---

# PR Review: fix(map): job center and shelter map keys stop naming data center sites

## Summary

Automated review (#648) for PR #4048 on `fix/4044-location-cluster-key`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/locationClusterKey4044.test.ts`
- `web_app/src/components/stance/siteMarkers.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `7a9244a8508a`.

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
