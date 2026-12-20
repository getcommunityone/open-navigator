---
pr: 4952
branch: perf/4949-search-ui-waterfall
title: "perf(search): lazy-load filter catalogs and skip unscoped grants fallback"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: de2af5bb75952fec8d4c972ea855192feec05beb
verdict: approve
---

# PR Review: perf(search): lazy-load filter catalogs and skip unscoped grants fallback

## Summary

Automated review (#648) for PR #4952 on `perf/4949-search-ui-waterfall`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/searchTabCounts.test.ts`
- `web_app/src/lib/searchTabCounts.ts`
- `web_app/src/pages/UnifiedSearch.tsx`

## CI Status

See the PR checks on `de2af5bb7595`.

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
