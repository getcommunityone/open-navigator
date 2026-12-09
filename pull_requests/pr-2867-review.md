---
pr: 2867
branch: feat/2823-body-filter-dropdown
title: "feat(web): Body filter on a place's meetings in search"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: b55db39354e6335f2b77c845f9790acc21a9afea
verdict: approve
---

# PR Review: feat(web): Body filter on a place's meetings in search

## Summary

Automated review (#648) for PR #2867 on `feat/2823-body-filter-dropdown`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/meetings.ts`
- `web_app/src/components/BodyFilter.test.tsx`
- `web_app/src/components/BodyFilter.tsx`
- `web_app/src/lib/bodyFilter.ts`
- `web_app/src/pages/UnifiedSearch.tsx`
- `web_docs/docs/development/meeting-body-filter.md`

## CI Status

See the PR checks on `b55db39354e6`.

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
