---
pr: 2215
branch: feat/2204-str-alliances
title: "feat(dbt): short-term rental alliances from nonprofit data (#2204)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 1c6b9f77e1cfdeac5aa6a2c0489dd3eda25d30d5
verdict: approve
---

# PR Review: feat(dbt): short-term rental alliances from nonprofit data (#2204)

## Summary

Automated review (#648) for PR #2215 on `feat/2204-str-alliances`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_str_alliance.yml`
- `dbt_project/models/marts/str_alliance.sql`
- `dbt_project/seeds/_schema_str_alliance_exclusion.yml`
- `dbt_project/seeds/str_alliance_exclusion.csv`
- `web_docs/docs/development/short-term-rental-companies.md`

## CI Status

See the PR checks on `1c6b9f77e1cf`.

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
