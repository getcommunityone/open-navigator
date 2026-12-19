---
pr: 4722
branch: feat/552-dc-caption-passages
title: "feat(dc): make captions of company-meeting recordings searchable passages (#552)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 9ee637a7421ea56e6d5fdb555a637ccc02b0c5bf
verdict: approve
---

# PR Review: feat(dc): make captions of company-meeting recordings searchable passages (#552)

## Summary

Automated review (#648) for PR #4722 on `feat/552-dc-caption-passages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `dbt_project/contracts/data_center_community_event_passage.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_data_center_community_event.yml`
- `dbt_project/models/marts/data_center_community_event_passage.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/tests/test_neon_sync_data_center_tables.py`
- `tests/test_api_dc_meeting_passages_552.py`
- `web_docs/docs/development/data-center-community-meetings.md`

## CI Status

See the PR checks on `9ee637a7421e`.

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
