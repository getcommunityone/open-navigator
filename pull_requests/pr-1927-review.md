---
pr: 1927
branch: feat/1846-meeting-headline-mart
title: "feat(dbt): serve meeting headlines with street addresses stripped (#1846)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 4de30f2707c0f2b3d1768512e78cb540a53ac2ce
verdict: approve
---

# PR Review: feat(dbt): serve meeting headlines with street addresses stripped (#1846)

## Summary

Automated review (#648) for PR #1927 on `feat/1846-meeting-headline-mart`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_headline.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/strip_street_address.sql`
- `dbt_project/models/marts/_schema_meeting_headline.yml`
- `dbt_project/models/marts/meeting_headline.sql`
- `dbt_project/models/staging/_schema_stg_meeting_headline_ai.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_meeting_headline_ai.sql`
- `dbt_project/tests/assert_meeting_headline_no_street_address.sql`
- `dbt_project/tests/assert_strip_street_address_rule.sql`
- `pull_requests/pr-1927-review.md`
- `web_docs/docs/development/data-contracts.md`
- `web_docs/docs/development/meeting-headline-serving.md`

## CI Status

See the PR checks on `4de30f2707c0`.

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
