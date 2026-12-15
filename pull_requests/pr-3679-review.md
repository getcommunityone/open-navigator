---
pr: 3679
branch: fix/2890-local-legislation-edges
title: "fix(dbt): keep local legislation numbers, titles, and final readings"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 5dbfd3bd5ecf8de876cef748d0c7de6163d6b1f6
verdict: approve
---

# PR Review: fix(dbt): keep local legislation numbers, titles, and final readings

## Summary

Automated review (#648) for PR #3679 on `fix/2890-local-legislation-edges`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project.yml`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/intermediate/int_local_legislation__mention.sql`
- `dbt_project/models/marts/_schema_local_legislation.yml`
- `dbt_project/seeds/local_legislation_final_reading.csv`
- `web_docs/docs/development/legislative-item-model.md`
- `web_docs/docs/development/openpublica-votes-and-comments.md`

## CI Status

See the PR checks on `5dbfd3bd5ecf`.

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
