---
pr: 4167
branch: feat/2897-facility-care-link-model
title: "feat(help): build the facility_care_link model over a hand-checked seed"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: fcadb41d3d9e2a456a84fc0aee12bde4838372f4
verdict: approve
---

# PR Review: feat(help): build the facility_care_link model over a hand-checked seed

## Summary

Automated review (#648) for PR #4167 on `feat/2897-facility-care-link-model`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/facility_care_link.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_facility_care_link.yml`
- `dbt_project/models/marts/facility_care_link.sql`
- `dbt_project/seeds/_schema_facility_care_link_seed.yml`
- `dbt_project/seeds/facility_care_link_seed.csv`
- `dbt_project/tests/assert_facility_care_link_fresh_and_allowed.sql`
- `dbt_project/tests/assert_facility_care_link_one_per_facility_kind.sql`
- `tests/db/test_facility_care_link_model_2897.py`
- `web_docs/docs/development/help-agent-design.md`

## CI Status

See the PR checks on `fcadb41d3d9e`.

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
