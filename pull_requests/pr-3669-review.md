---
pr: 3669
branch: perf/3663-grant-reuse-id-dup-indexes
title: "perf(dbt): grant reuses grant_id from int_grants__line; drop duplicate weekly_edition PK indexes"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 093cbdb02439c756fad89acf19d93f505ab58379
verdict: approve
---

# PR Review: perf(dbt): grant reuses grant_id from int_grants__line; drop duplicate weekly_edition PK indexes

## Summary

Automated review (#648) for PR #3669 on `perf/3663-grant-reuse-id-dup-indexes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_grants__line.sql`
- `dbt_project/models/marts/grant.sql`
- `dbt_project/models/marts/weekly_edition.sql`
- `dbt_project/models/marts/weekly_edition_item.sql`

## CI Status

See the PR checks on `093cbdb02439`.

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
