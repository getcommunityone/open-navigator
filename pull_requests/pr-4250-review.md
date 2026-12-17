---
pr: 4250
branch: fix/4151-drop-county-query
title: "fix(places): stop showing a county filter the list does not apply"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 16ade658e5f86dabed5c76f5c67ced17b56fe001
verdict: approve
---

# PR Review: fix(places): stop showing a county filter the list does not apply

## Summary

Automated review (#648) for PR #4250 on `fix/4151-drop-county-query`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/placesFilters.test.ts`
- `web_app/src/lib/placesFilters.ts`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_app/src/pages/JurisdictionsSearchDistrictCounty.test.tsx`
- `web_app/src/pages/JurisdictionsSearchFilters.test.tsx`
- `web_docs/docs/development/search-places-handoff.md`

## CI Status

See the PR checks on `16ade658e5f8`.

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
