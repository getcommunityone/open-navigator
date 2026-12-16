---
pr: 4132
branch: fix/4129-grants-full-build-temp
title: "fix(dbt): build int_grants__line from scratch under the 5 GB temp limit"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 73de4dbecb04dbeac6103d46196a7a2c322bc75d
verdict: approve
---

# PR Review: fix(dbt): build int_grants__line from scratch under the 5 GB temp limit

## Summary

Automated review (#648) for PR #4132 on `fix/4129-grants-full-build-temp`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_grants__line.sql`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `73de4dbecb04`.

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
