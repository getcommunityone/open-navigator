---
pr: 2852
branch: fix/2844-quality-page-sources
title: "fix(data-explorer): quality page counts Wikipedia and owner-lookup websites, refreshed to 9 Dec (#2844)"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 6f6e7abd862a4e8400b1c0878daf5dbef13e845c
verdict: approve
---

# PR Review: fix(data-explorer): quality page counts Wikipedia and owner-lookup websites, refreshed to 9 Dec (#2844)

## Summary

Automated review (#648) for PR #2852 on `fix/2844-quality-page-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/jurisdiction_mapping_primary_from_source_columns.sql`
- `packages/ingestion/src/ingestion/jurisdictions/mapping/export_quality_json.py`
- `web_app/src/pages/jurisdiction-quality/EntityQualityDashboard.tsx`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `6f6e7abd862a`.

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
