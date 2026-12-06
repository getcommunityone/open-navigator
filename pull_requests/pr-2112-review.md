---
pr: 2112
branch: fix/2111-current-version-most-read
title: "fix(dbt): a partial re-read under new wording no longer replaces a full read on the maps"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 08f02fcd5f91d3de00714261dd5299c07c579d13
verdict: approve
---

# PR Review: fix(dbt): a partial re-read under new wording no longer replaces a full read on the maps

## Summary

Automated review (#648) for PR #2112 on `fix/2111-current-version-most-read`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/proposition_area_summary.sql`
- `dbt_project/models/marts/proposition_place_summary.sql`
- `dbt_project/models/staging/_schema_stg_jev__proposition_validation.yml`
- `dbt_project/models/staging/_schema_stg_jev__transcript_proposition.yml`
- `dbt_project/models/staging/stg_jev__proposition_validation.sql`
- `dbt_project/models/staging/stg_jev__transcript_proposition.sql`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `08f02fcd5f91`.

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
