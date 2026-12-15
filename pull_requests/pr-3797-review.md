---
pr: 3797
branch: fix/3791-grants-latest-filing
title: "fix(money): keep only the latest filing's grants when a return is amended"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: ac9ea1f40224369c88e25e9ffdfdffc4533765e5
verdict: approve
---

# PR Review: fix(money): keep only the latest filing's grants when a return is amended

## Summary

Automated review (#648) for PR #3797 on `fix/3791-grants-latest-filing`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_grants__line.sql`
- `dbt_project/tests/assert_grant_line_one_filing_per_grantor_year.sql`
- `web_docs/docs/development/company-funding.md`

## CI Status

See the PR checks on `ac9ea1f40224`.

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
