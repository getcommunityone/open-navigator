---
pr: 1848
branch: fix/1842-census-rail-years
title: "fix(census-map): the Year control lists every year, and a rail button shows what it opened"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 3904b2fc6551de54f07e683068014ea9503e708f
verdict: approve
---

# PR Review: fix(census-map): the Year control lists every year, and a rail button shows what it opened

## Summary

Automated review (#648) for PR #1848 on `fix/1842-census-rail-years`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/census/export_census_map_static.py`
- `packages/ingestion/tests/test_census_manifest_vintages.py`
- `web_app/src/pages/CensusDrilldownMapPage.tsx`

## CI Status

See the PR checks on `3904b2fc6551`.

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
