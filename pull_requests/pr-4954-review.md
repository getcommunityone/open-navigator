---
pr: 4954
branch: perf/4951-map-site-points-county
title: "perf(map): omit null fields from site-points and drop stale county on state switch"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 656714f2cf6212ac36e5e551f9b3decb3eccc6fd
verdict: approve
---

# PR Review: perf(map): omit null fields from site-points and drop stale county on state switch

## Summary

Automated review (#648) for PR #4954 on `perf/4951-map-site-points-county`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `pull_requests/pr-4954-review.md`
- `web_app/src/pages/HomeV9.tsx`

## CI Status

See the PR checks on `656714f2cf62`.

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
