---
pr: 3831
branch: perf/3408-site-points-state-filter
title: "perf(home): drilled state loads its own sites and skips national quote payloads"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: cf6b5e23ea1ac6738bb4ea949cc057e7f5b0d704
verdict: approve
---

# PR Review: perf(home): drilled state loads its own sites and skips national quote payloads

## Summary

Automated review (#648) for PR #3831 on `perf/3408-site-points-state-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeDataStories.tsx`
- `web_app/src/components/home/HomeShapeMap.tsx`
- `web_app/src/components/stance/sitePointsQuery.test.ts`
- `web_app/src/components/stance/sitePointsQuery.ts`
- `web_docs/docs/development/site-look-and-navigation.md`

## CI Status

See the PR checks on `cf6b5e23ea1a`.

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
