---
pr: 1948
branch: feat/1794-proposition-readings-grain
title: "feat(data): bronze and dbt grain for v4 proposition readings, with a per-place publish rule"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 43331f20e9bdba6c52bb2da0613fc65c0aa9e612
verdict: approve
---

# PR Review: feat(data): bronze and dbt grain for v4 proposition readings, with a per-place publish rule

## Summary

Automated review (#648) for PR #1948 on `feat/1794-proposition-readings-grain`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/proposition_meeting_reading.odcs.yaml`
- `dbt_project/contracts/proposition_place_summary.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_proposition_meeting_reading.yml`
- `dbt_project/models/marts/_schema_proposition_place_summary.yml`
- `dbt_project/models/marts/proposition_meeting_reading.sql`
- `dbt_project/models/marts/proposition_place_summary.sql`
- `dbt_project/models/staging/_schema_stg_jev__transcript_proposition.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_jev__transcript_proposition.sql`
- `packages/llm/src/llm/typesafe/proposition_store.py`
- `packages/llm/tests/test_proposition_store.py`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `43331f20e9bd`.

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
