---
pr: 4098
branch: feat/2927-district-county-filter
title: "feat(lookup): list a county's special districts from the ZIP lookup"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: c7e63420384d31162e3bbe9a37aa3c1396f899bf
verdict: approve
---

# PR Review: feat(lookup): list a county's special districts from the ZIP lookup

## Summary

Automated review (#648) for PR #4098 on `feat/2927-district-county-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_district_county_filter_2927.py`
- `web_app/src/components/AddressLookup.tsx`
- `web_app/src/components/ZipSplitQuestions.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/JurisdictionsSearch.tsx`
- `web_app/src/pages/JurisdictionsSearchDistrictCounty.test.tsx`
- `web_app/src/utils/zipLookup.ts`
- `web_app/src/utils/zipLookupDistricts.test.ts`
- `web_docs/docs/development/zip-lookup-by-boundary.md`

## CI Status

See the PR checks on `c7e63420384d`.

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
