---
pr: 3151
branch: fix/2771-mojibake-place-names
title: "fix(dbt): repair accented place names garbled in jurisdictions (#2771)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: dca405acb4253026c4429f68062e500a9734208e
verdict: approve
---

# PR Review: fix(dbt): repair accented place names garbled in jurisdictions (#2771)

## Summary

Automated review (#648) for PR #3151 on `fix/2771-mojibake-place-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/repair_mojibake.sql`
- `dbt_project/models/intermediate/int_jurisdictions.sql`
- `dbt_project/tests/assert_jurisdiction_names_not_mojibake.sql`
- `packages/ingestion/src/ingestion/census/counties.py`
- `packages/scrapers/src/scrapers/census/download_census_gazetteer.py`
- `packages/scrapers/tests/test_gazetteer_encoding_2771.py`

## CI Status

See the PR checks on `dca405acb425`.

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
