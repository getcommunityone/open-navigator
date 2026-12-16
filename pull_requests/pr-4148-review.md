---
pr: 4148
branch: fix/4144-search-all-states
title: "fix(search): the state filter lists every state and keeps the one you pick"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: ea966b03e602886c07b62b5fb6a6d30234b0da7a
verdict: approve
---

# PR Review: fix(search): the state filter lists every state and keeps the one you pick

## Summary

Automated review (#648) for PR #4148 on `fix/4144-search-all-states`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/searchStateFilter.test.ts`
- `web_app/src/lib/searchStateFilter.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_app/src/pages/UnifiedSearchStateFilter.test.tsx`

## CI Status

See the PR checks on `ea966b03e602`.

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
