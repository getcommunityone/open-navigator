---
pr: 5917
branch: feat/5913-elected-mayors
title: "feat(scrapers): newly elected mayors from archive.org's copy of the Conference of Mayors' results (#5913)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 885e108c938c0e4debdd158a3f93d9893a7af801
verdict: approve
---

# PR Review: feat(scrapers): newly elected mayors from archive.org's copy of the Conference of Mayors' results (#5913)

## Summary

Automated review (#648) for PR #5917 on `feat/5913-elected-mayors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/macros/ensure_uscm_tables.sql`
- `dbt_project/models/intermediate/_schema_int_uscm__mayor.yml`
- `dbt_project/models/intermediate/int_uscm__mayor.sql`
- `dbt_project/models/staging/_schema_stg_uscm__mayor_election.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_uscm__mayor_election.sql`
- `packages/scrapers/src/scrapers/uscm/election_winners.py`
- `packages/scrapers/tests/test_uscm_election_winners_5913.py`
- `tests/db/test_uscm_mayor_5906.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `885e108c938c`.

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
