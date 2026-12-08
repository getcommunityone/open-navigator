---
pr: 2171
branch: feat/2146-data-center-ballot-seeds
title: "feat(data): seed 2026 data-center ballot measures and tracker actions with citations"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: f59f465587bfd423aa5cd78b9caff3a7fb375c2a
verdict: approve
---

# PR Review: feat(data): seed 2026 data-center ballot measures and tracker actions with citations

## Summary

Automated review (#648) for PR #2171 on `feat/2146-data-center-ballot-seeds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/ballot_measure_data_center.odcs.yaml`
- `dbt_project/contracts/data_center_community_action.odcs.yaml`
- `dbt_project/contracts/data_center_community_action_source.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_ballot_measure_data_center.yml`
- `dbt_project/models/marts/_schema_data_center_community_action.yml`
- `dbt_project/models/marts/ballot_measure_data_center.sql`
- `dbt_project/models/marts/data_center_community_action.sql`
- `dbt_project/models/marts/data_center_community_action_source.sql`
- `dbt_project/seeds/ballot_measure_data_center_seed.csv`
- `dbt_project/seeds/data_center_community_action_seed.csv`
- `dbt_project/seeds/data_center_community_action_source_seed.csv`
- `dbt_project/seeds/schema.yml`
- `packages/ingestion/src/ingestion/data_centers/build_action_seeds.py`
- `pull_requests/pr-2171-review.md`
- `web_docs/docs/development/data-center-ballot-and-action-seeds.md`

## CI Status

See the PR checks on `f59f465587bf`.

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
