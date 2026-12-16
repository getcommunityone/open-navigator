---
pr: 3792
branch: feat/3789-irs-list-refresh
title: "feat(irs): download the current IRS nonprofit list and count only nonprofits on it"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 5eb7fa2b4d467c9edac5b7c4152b7ba52caf6ccc
verdict: approve
---

# PR Review: feat(irs): download the current IRS nonprofit list and count only nonprofits on it

## Summary

Automated review (#648) for PR #3792 on `feat/3789-irs-list-refresh`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `CITATIONS.md`
- `dbt_project/models/intermediate/int_nonprofits_unified.sql`
- `dbt_project/models/staging/_staging.yml`
- `packages/ingestion/src/ingestion/irs/bmf.py`
- `packages/ingestion/src/ingestion/irs/bmf_refresh.py`
- `packages/ingestion/tests/test_irs_bmf_refresh.py`
- `tests/db/test_irs_bmf_refresh_3789.py`

## CI Status

See the PR checks on `5eb7fa2b4d46`.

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
