---
pr: 2914
branch: fix/2900-dbt-index-rebuild
title: "fix(dbt): indexes survive rebuilds on eight models"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: b52500ad1607788d2fd14c8cf7b1e2bae22aa471
verdict: approve
---

# PR Review: fix(dbt): indexes survive rebuilds on eight models

## Summary

Automated review (#648) for PR #2914 on `fix/2900-dbt-index-rebuild`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/alpr_camera.sql`
- `dbt_project/models/marts/company_grant.sql`
- `dbt_project/models/marts/homeless_resource.sql`
- `dbt_project/models/marts/job_resource.sql`
- `dbt_project/models/marts/meeting_body_type.sql`
- `dbt_project/models/marts/place_meeting_mention.sql`
- `dbt_project/models/marts/recorded_meeting_year.sql`
- `dbt_project/models/staging/census_boundary/stg_census_boundary.sql`
- `web_docs/docs/development/dbt-index-rule.md`

## CI Status

See the PR checks on `b52500ad1607`.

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
