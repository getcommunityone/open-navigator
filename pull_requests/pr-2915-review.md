---
pr: 2915
branch: feat/2874-tracked-special-districts
title: "feat(dbt): track the special districts that matter"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: f8e0355cacddecc73a7d4a1b0dfb3d66ed921445
verdict: approve
---

# PR Review: feat(dbt): track the special districts that matter

## Summary

Automated review (#648) for PR #2915 on `feat/2874-tracked-special-districts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_special_districts.yml`
- `dbt_project/models/marts/special_districts.sql`
- `web_docs/docs/data-sources/census-government-units.md`
- `web_docs/docs/development/special-districts-tracking.md`

## CI Status

See the PR checks on `f8e0355cacdd`.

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
