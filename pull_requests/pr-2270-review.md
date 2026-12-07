---
pr: 2270
branch: feat/1824-dated-meeting-sources
title: "feat(scrapers): dated history of each government's meeting sources"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 151caa5746ab2579e6388dcdb18da044e075b8ba
verdict: approve
---

# PR Review: feat(scrapers): dated history of each government's meeting sources

## Summary

Automated review (#648) for PR #2270 on `feat/1824-dated-meeting-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/jurisdiction_meeting_source.odcs.yaml`
- `dbt_project/contracts/jurisdiction_meeting_source_history.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_meeting_source_history_table.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_jurisdiction_meeting_source.yml`
- `dbt_project/models/marts/jurisdiction_meeting_source.sql`
- `dbt_project/models/marts/jurisdiction_meeting_source_history.sql`
- `dbt_project/models/staging/_schema_stg_platform_meetings.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_jurisdiction_meeting_source_history.sql`
- `packages/scrapers/src/scrapers/discovery/meeting_source_history.py`
- `packages/scrapers/src/scrapers/discovery/survey_meeting_sources.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/test_meeting_source_history_1824.py`
- `pull_requests/pr-2270-review.md`
- `web_docs/docs/development/meeting-source-history.md`

## CI Status

See the PR checks on `151caa5746ab`.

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
