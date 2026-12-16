---
pr: 4123
branch: perf/4056-websites-build-time
title: "perf(dbt): int_jurisdiction_websites splits names into words only for names that already match"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: d38a6fb7884cce9713b741c7a3bf08e7b6911cd0
verdict: approve
---

# PR Review: perf(dbt): int_jurisdiction_websites splits names into words only for names that already match

## Summary

Automated review (#648) for PR #4123 on `perf/4056-websites-build-time`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_jurisdiction_websites.sql`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `d38a6fb7884c`.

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
