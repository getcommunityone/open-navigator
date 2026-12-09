---
pr: 2891
branch: feat/2827-local-legislation
title: "feat(dbt): local_legislation and local_legislation_action from Open Publica votes and our meeting analysis"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: ffc64280ef97a0e22b50cbb0bae050e39bf0a202
verdict: approve
---

# PR Review: feat(dbt): local_legislation and local_legislation_action from Open Publica votes and our meeting analysis

## Summary

Automated review (#648) for PR #2891 on `feat/2827-local-legislation`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_local_legislation__mention.sql`
- `dbt_project/models/marts/_schema_local_legislation.yml`
- `dbt_project/models/marts/local_legislation.sql`
- `dbt_project/models/marts/local_legislation_action.sql`
- `web_docs/docs/development/openpublica-votes-and-comments.md`

## CI Status

See the PR checks on `ffc64280ef97`.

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
