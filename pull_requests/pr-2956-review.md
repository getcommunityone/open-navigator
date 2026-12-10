---
pr: 2956
branch: feat/2948-datacentersatlas-hearing-leads
title: "feat(data-centers): load Data Centers Atlas hearings as hearing leads"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: ad6a4b313da1a74ce21de0b5761d5fbcd6124969
verdict: approve
---

# PR Review: feat(data-centers): load Data Centers Atlas hearings as hearing leads

## Summary

Automated review (#648) for PR #2956 on `feat/2948-datacentersatlas-hearing-leads`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/staging/data_centers/_schema_stg_data_center_hearing_tracker_lead.yml`
- `dbt_project/models/staging/data_centers/stg_data_center_hearing_tracker_lead.sql`
- `packages/ingestion/src/ingestion/data_centers/load_hearing_tracker_leads.py`
- `packages/ingestion/tests/test_load_hearing_tracker_leads.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/data-center-hearings.md`

## CI Status

See the PR checks on `ad6a4b313da1`.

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
